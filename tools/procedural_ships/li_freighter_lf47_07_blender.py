"""LF47/07 Blender authoring, measurement and extraction. Use blender_workspace."""
import json
from pathlib import Path
import sys
import bpy
import bmesh
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
import numpy as np
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_freighter_lf47_06_blender as prev

lf=prev.lf
OUT=prev.OUT.parent/'lf47_07'
BLEND=OUT/'li_pir_freighter_07.blend'
GEOM=OUT/'geometry.json'
DMG='09   Survivor damage'
DYNAMIC='10   Cargo hatch pivots'
CAMS={
    'bay':((1,.069,-.31),(1.6,4.52,6.12),10.02,1550,925),
    'across':((-1,0,0),(-1.6,4.38,6.28),8.83,1430,820),
    'hold':((1,.16,.68),(.48,4.15,5.84),11.47,1480,1000),
    'wound':((1,.23,.37),(2,.4,.6),15.15,1560,977),
    'failure':((.77,.34,1),(0,1.56,13.8),7.45,1240,990),
    'cargo':((1,.39,-.71),(0,.68,.1),32.2,1550,895),
}


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def write(path,data):
    path.write_text(json.dumps(data),encoding='utf8')


def source():
    data=read(GEOM)
    for path,digest in data['sources'].items():
        assert lf.sha(Path(path))==digest
    for m in data['materials'].values():
        if m['image']:
            m['image']=str(OUT/m['image'])
    return data


def keys(obj,field,values):
    for frame,v in values:
        setattr(obj,field,v)
        obj.keyframe_insert(data_path=field,frame=frame)
    act=obj.animation_data.action
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:
                        key.interpolation='LINEAR'


def animate(scene,data):
    markers={1:'Flight',49:'Dock',61:'Launch',181:'Extend',229:'Extended',
             241:'Hatch closed',265:'Opening',289:'Open',313:'Close',361:'Closed'}
    scene.frame_start,scene.frame_end=1,361
    scene.render.fps=24
    for frame,label in markers.items():
        scene.timeline_markers.new(label,frame=frame)
    pivots=bpy.data.collections.new(DYNAMIC)
    scene.collection.children.link(pivots)
    pivots.hide_render=True
    ease=[.5-.5*np.cos(t*np.pi/48) for t in range(49)]
    for i,side in enumerate(('L','R')):
        sign=(-1,1)[i]
        slide=scene.objects[side+' Fan slide']
        flight,dock=Vector(slide['flight']),Vector(slide['dock'])
        keys(slide,'location',[(1+t,flight.lerp(dock,q)) for t,q in enumerate(ease)]+
                              [(181+t,dock.lerp(flight,q)) for t,q in enumerate(ease)])
        door=scene.objects[side+' Cargo hatch']
        center=lf.native(data['origins'][door['source_part']])
        hinge=bpy.data.objects.new(side+' Side hatch',None)
        pivots.objects.link(hinge)
        hinge.location=center
        hinge.empty_display_type='ARROWS'
        hinge.empty_display_size=.33
        door.parent=hinge
        door.matrix_parent_inverse=Matrix.Translation(-center)
        angle=-sign*data['angle']
        keys(hinge,'rotation_euler',[(241+t,(0,angle*q,0)) for t,q in enumerate(ease)]+
                                   [(313+t,(0,angle*(1-q),0)) for t,q in enumerate(ease)])
        for label in (' Bay axis',' Bay closed',' Bay open'):
            bpy.data.objects.remove(scene.objects[side+label],do_unlink=True)
    scene.frame_set(1)


def assemble(data):
    bpy.ops.wm.open_mainfile(filepath=str(prev.BLEND))
    scene,device=prev.setup()
    lf.check_sources(scene,prev.read())
    scene.name='li_pir_freighter   LF47 07'
    scene['revision']='LF47/07'
    scene['geometry_sha256']=lf.sha(GEOM)
    scene['source_blend_sha256']=lf.sha(prev.BLEND)
    mats={}
    for name,spec in data['materials'].items():
        mat=bpy.data.materials.get(name)
        if mat is None:
            mat=lf.material(name,spec)
        mat['library']=spec['library']
        mat['texture']=spec['texture']
        mats[name]=mat
    hold=bpy.data.collections.new('08b  Cargo hold')
    scene.collection.children.link(hold)
    for row in data['objects']:
        label=row['label']
        ob=scene.objects.get(label)
        if ob is None:
            ob=lf.build_mesh(hold,label,row['faces'],mats)
        elif label in ('Power house','Centre roof spine','Turtleback'):
            temp=lf.build_mesh(ob.users_collection[0],label+' new',row['faces'],mats)
            prior=ob.data
            ob.data=temp.data
            bpy.data.objects.remove(temp,do_unlink=True)
            if not prior.users:
                bpy.data.meshes.remove(prior)
            ob.data.name=label
        else:
            for index,m in enumerate(ob.data.materials):
                ob.data.materials[index]=mats[m.name if m.name in mats else 'pir_'+m.name]
        ob['source_part']=row['owner']
    dmg=bpy.data.collections.new(DMG)
    scene.collection.children.link(dmg)
    for owner,rows in data['caps'].items():
        group=bpy.data.collections.new('After '+owner)
        dmg.children.link(group)
        for row in rows:
            ob=lf.build_mesh(group,owner+' '+row['label'],row['faces'],mats)
            ob['damage_for']=owner
    dmg.hide_render=True
    dmg.hide_viewport=True
    animate(scene,data)
    rigs=bpy.data.collections['Cameras and lights']
    for name,(direction,focus,scale,w,h) in CAMS.items():
        cam=bpy.data.cameras.new(name)
        cam.type='ORTHO'
        ob=bpy.data.objects.new(name,cam)
        rigs.objects.link(ob)
        axis=lf.native(direction).normalized()
        cam.ortho_scale=scale
        ob.location=lf.native(focus)+58*axis
        ob.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    scene.camera=scene.objects['hero']
    bpy.context.view_layer.update()
    return scene,device


def inspect(scene,data,device):
    scene.frame_set(1)
    all_rows=list(data['objects'])
    for owner,rows in data['caps'].items():
        all_rows.extend(dict(r,label=owner+' '+r['label']) for r in rows)
    checks=lf.inspect(scene)
    proof=lf.check_sources(scene,dict(objects=all_rows,materials=data['materials']))
    errors=[]
    for name,row in checks.items():
        if row['imported']:
            continue
        me=scene.objects[name].data
        xyz=np.array([v.co for v in me.vertices])
        p=xyz[[t.vertices[:] for t in me.loop_triangles]]
        if (row['non_contiguous_edges'] or row['self_intersections'] or row['flat_uv'] or
                row['degenerate_triangles'] or np.linalg.det(p).sum()<=0):
            errors.append(name)
    return dict(device=device,**proof,meshes=checks,errors=errors)


def render(scene,data,name,frame,prefix,damage=(),scale=100):
    scene.frame_set(frame)
    only=set(damage)
    if damage:
        group=bpy.data.collections[DMG]
        group.hide_render=False
        for child in group.children:
            child.hide_render=child.name[6:] not in only
        for r in data['objects']:
            owner=r['owner'].replace('sidepanel2_','sidepanel_')
            scene.objects[r['label']].hide_render=owner in only
    scene.camera=scene.objects[name]
    if name in CAMS:
        w,h=CAMS[name][-2:]
    else:
        w,h=prev.VIEWS[name][-2:]
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.resolution_percentage=scale
    scene.render.use_persistent_data=True
    scene.render.filepath=str(OUT/(prefix+'.jpg'))
    bpy.ops.render.render(write_still=True)
    if damage:
        group.hide_render=True
        for r in data['objects']:
            scene.objects[r['label']].hide_render=False


def probe(scene,data):
    static=[]
    for row in data['objects']:
        if row['label'].endswith('Cargo hatch'):
            continue
        ob=scene.objects[row['label']]
        static.append((ob.name,BVHTree.FromObject(ob,bpy.context.evaluated_depsgraph_get())))
    hits=[]
    motion={}
    for f in range(1,362):
        scene.frame_set(f)
        for side in ('L','R'):
            for kind in [' Cargo hatch',' Fan casting']:
                ob=scene.objects[side+kind]
                motion.setdefault(ob['source_part'],[]).append([list(v) for v in ob.matrix_world])
                if kind==' Cargo hatch' and 241<=f<=289:
                    pts=[ob.matrix_world@v.co for v in ob.data.vertices]
                    tree=BVHTree.FromPolygons(pts,[list(p.vertices) for p in ob.data.polygons])
                    for name,other in static:
                        if tree.overlap(other):
                            hits.append([side,f,name])
    print('QA hatch collisions',len(hits),hits[:6])
    scene.frame_set(289)
    rays=0
    dg=bpy.context.evaluated_depsgraph_get()
    for y in (3.81,4.07,4.42,4.83,5.102):
        for z in np.linspace(4.44,8.231,17):
            hit,pos,n,i,ob,mat=scene.ray_cast(dg,lf.native((-10,y,z)),Vector((1,0,0)),distance=20.)
            if hit:
                print('BAD through',y,z,ob.name)
                break
            rays+=1
    print('QA through',rays)
    scene.frame_set(1)
    return dict(motion=motion,contacts=hits,through=rays)


def study(data):
    scene,device=assemble(data)
    result=inspect(scene,data,device)
    result.update(probe(scene,data))
    print('QA issues',result['errors'])
    write(OUT/'probe.json',result)
    scene.cycles.samples=6
    for name,frame in [('bay',1),('bay',267),('bay',289),('hero',1),('across',289),('hold',289)]:
        render(scene,data,name,frame,'test_'+name+str(frame),scale=57)
    for name in ['failure','wound','quarter']:
        render(scene,data,name,1,'test_'+name,list(data['caps']),59)


if __name__=='__main__' and 'study' in sys.argv:
    study(source())


def working(data):
    if BLEND.exists():
        raise FileExistsError(BLEND)
    scene,device=assemble(data)
    before=inspect(scene,data,device)
    movement=probe(scene,data)
    assert not before['errors'] and not movement['contacts'] and movement['through']==85
    scene.render.filepath='//'
    scene.render.resolution_percentage=100
    scene.cycles.samples=14
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    reopened(data,before,movement)


def reopened(data,before=None,movement=None):
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=prev.setup()
    assert scene['geometry_sha256']==lf.sha(GEOM)
    report=inspect(scene,data,device)
    check=probe(scene,data)
    assert not report['errors'] and not check['contacts'] and check['through']==85
    if before:
        assert report==before
        for key,m in movement['motion'].items():
            assert np.allclose(m,check['motion'][key],atol=2e-6)
    report.update(sha256=lf.sha(BLEND),geometry=lf.sha(GEOM),through=check['through'],
                  contacts=check['contacts'])
    write(OUT/'motion.json',check['motion'])
    write(OUT/'review.json',report)
    print('QA reopened',report['sha256'],report['vertex_and_uv_corners'])


def gallery(scene,data):
    groups=list(data['caps'])
    for name in ('hero','side','chase','below','quarter'):
        render(scene,data,name,1,name)
    for name,frame in [('bay',241),('bay',265),('bay',289),('across',289),('hold',289),
                       ('cargo',289),('rear',1),('rear',49)]:
        render(scene,data,name,frame,name+str(frame))
    for camera,label,active in [('failure','upper',[groups[0]]),('failure','lower',[groups[2]]),
            ('fan','port_damage',[groups[1]]),('wound','starboard_damage',[groups[3]]),
            ('quarter','all_damage',groups),('failure','both_engines',[groups[0],groups[2]])]:
        render(scene,data,camera,1,label,active)


def movie(scene,data):
    (OUT/'motion').mkdir(exist_ok=True)
    scene.cycles.samples=4
    for i in range(49):
        render(scene,data,'bay',241+i,'motion/f%03d'%i,scale=60)


def valid_reduction(me):
    bm=bmesh.new()
    bm.from_mesh(me)
    closed=all(e.is_contiguous for e in bm.edges)
    bm.free()
    if not closed:
        return False
    me.calc_loop_triangles()
    xyz=np.array([v.co for v in me.vertices])
    faces=np.array([t.vertices[:] for t in me.loop_triangles])
    if not len(faces):
        return False
    p=xyz[faces]
    areas=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    if np.linalg.norm(areas,axis=1).min()<1.e-7 or np.linalg.det(p).sum()<=0:
        return False
    tree=BVHTree.FromPolygons(xyz.tolist(),faces.tolist(),all_triangles=True)
    return not any(i<j and not set(faces[i]).intersection(faces[j]) for i,j in tree.overlap(tree))


def extract_mesh(me,reduced):
    me.calc_loop_triangles()
    uv=me.uv_layers['Native'].data
    materials=[m.name for m in me.materials]
    tris=[]
    for tri in me.loop_triangles:
        mat=materials[tri.material_index]
        rows=[]
        for i,j in zip(tri.vertices,tri.loops):
            x,y,z=me.vertices[i].co
            a,b,c=tri.normal if reduced else me.corner_normals[j].vector
            u,v=uv[j].uv
            rows.append([x,z,-y,a,c,-b,u,1-v])
        if reduced:
            # At distant levels collapse can leave UVs on a straight line.
            # Keep each surviving patch centered on the same painted feature.
            t=np.array(rows)
            xyz=t[:,:3]
            a,b=xyz[1:]-xyz[0]
            axis=a/np.linalg.norm(a)
            other=np.cross(t[0,3:6],axis)
            chart=(xyz-xyz.mean(0))@np.array([axis,other]).T
            xy=t[:,6:]
            stretch=np.linalg.solve(chart[1:]-chart[0],xy[1:]-xy[0])
            L,s,R=np.linalg.svd(stretch)
            if s[1]<.002 or s[0]>s[1]*2.2:
                t[:,6:]=xy.mean(0)+chart@(L@R)*np.clip(s.mean(),.07,.35)
                rows=t.tolist()
        tris.append([mat,rows])
    return tris


def reduced_mesh(scene,ob,ratio):
    temp=bpy.data.objects.new('LOD test',ob.data)
    scene.collection.objects.link(temp)
    try:
        mod=temp.modifiers.new('Collapse','DECIMATE')
        mod.use_collapse_triangulate=True
        for r in np.arange(ratio,1.,.12):
            mod.ratio=float(r)
            bpy.context.view_layer.update()
            me=temp.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            if valid_reduction(me):
                return extract_mesh(me,True)
        return extract_mesh(ob.data,False)
    finally:
        bpy.data.objects.remove(temp,do_unlink=True)


def levels(scene,data):
    def make(rows,owner=''):
        result=[[],[]] if owner else [[],[],[]]
        for row in rows:
            name=row['label']
            obj=scene.objects[(owner+' ' if owner else '')+name]
            tris=extract_mesh(obj.data,False)
            for i,level in enumerate(result):
                if i and any(word in name for word in ('Hinge','Hold jamb','runner','Ceiling rib')):
                    continue
                if i and owner and name.startswith(('Rib','Duct 1','Duct 3')):
                    continue
                if i==2 and name in ('Window liner','Visor','Centre roof spine','R Roof spine','L Roof spine'):
                    continue
                part=tris
                keep=name.startswith(('Window liner','Rhino')) or name.endswith('Cargo hatch') or name=='Power house'
                if i and not keep and len(tris)>24:
                    ratio=.36 if owner else (.47 if i==1 else .185)
                    part=reduced_mesh(scene,obj,ratio)
                level.append(dict(owner=row['owner'],label=name,triangles=part))
        print('QA Levels',owner,[sum(len(o['triangles']) for o in l) for l in result])
        return result
    scene.frame_set(1)
    ship=make(data['objects'])
    damage={k:make(v,k) for k,v in data['caps'].items()}
    dest=OUT/'release'
    dest.mkdir(exist_ok=True)
    if (dest/'levels.json').exists():
        raise FileExistsError('Keep issued LOD levels')
    write(dest/'levels.json',dict(sha256=lf.sha(BLEND),ship=ship,caps=damage))


def editable(scene,data,out=OUT,blend=BLEND,motion_probe=probe):
    release=out/'release'
    path=release/blend.name
    if path.exists():
        raise FileExistsError(path)
    levels=read(release/'levels.json')
    controls=read(release/'controls.json')
    manifest=read(release/'manifest.json')
    assert lf.sha(blend)==manifest['blend']==levels['sha256']
    assert lf.sha(release/'levels.json')==manifest['levels']
    assert lf.sha(Path(manifest['animated']['path']))==manifest['animated']['sha256']
    scene.frame_set(1)
    control_text=bpy.data.texts.new('LF47_controls.json')
    control_text.write(json.dumps(controls,indent=2))
    control_text.use_fake_user=True
    scene['cmp_sha256']=manifest['animated']['sha256']
    mounts=bpy.data.collections.new('11   Hardpoints')
    mounts.hide_render=True
    mounts.hide_viewport=True
    scene.collection.children.link(mounts)
    basis=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
    for hp in controls['hardpoints']:
        values=hp['values']
        ob=bpy.data.objects.new(hp['name'],None)
        mounts.objects.link(ob)
        ob['source_part']=hp['owner']
        ob['kind']=hp['kind']
        ob.empty_display_type='ARROWS'
        ob.empty_display_size=.21
        ob.show_name=True
        ob.location=lf.native(np.array(values['Position'])+data['origins'][hp['owner']])
        orientation=Matrix(np.array(values['Orientation']).reshape(3,3).T)
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=(basis@orientation@basis.transposed()).to_quaternion()
        for side in ('L','R'):
            ref=scene.objects[side+' Fan casting']
            if hp['owner']==ref['source_part']:
                ob.parent=ref.parent
                ob.matrix_parent_inverse=ref.matrix_parent_inverse.copy()
    mats={k:bpy.data.materials[k] for k in data['materials']}
    def distant(title,rows):
        group=bpy.data.collections.new(title)
        group.hide_render=True
        group.hide_viewport=True
        scene.collection.children.link(group)
        for row in rows:
            name=title.split()[0]+' '+row['label']
            if title.startswith('Damage'):
                name='Far '+row['owner']+' '+row['label']
            ob=lf.build_mesh(group,name,row['triangles'],mats)
            ob['source_part']=row['owner']
    for i in (1,2):
        distant('LOD'+str(i)+'   Static flight',levels['ship'][i])
    distant('Damage   LOD1',[row for lods in levels['caps'].values() for row in lods[1]])
    # A separate view for each loss. Each scene shares its meshes with
    # the working scene, so edits are visible in the surviving assembly.
    for owner,rows in data['caps'].items():
        view=bpy.data.scenes.new('Loss   '+owner)
        view.frame_end=361
        view.render.fps=24
        view.world=scene.world
        view.render.engine='CYCLES'
        blender_workspace.configure_cycles_gpu(view)
        view.cycles.samples=14
        view.collection.children.link(bpy.data.collections['Cameras and lights'])
        for row in data['objects']:
            if row['owner'].replace('sidepanel2_','sidepanel_')!=owner:
                view.collection.objects.link(scene.objects[row['label']])
        for row in rows:
            view.collection.objects.link(scene.objects[owner+' '+row['label']])
        for control in ('L Fan slide','R Fan slide','Roof lift','L Side hatch','R Side hatch',
                        'L Deck slide','R Deck slide'):
            if control in scene.objects:
                view.collection.objects.link(scene.objects[control])
        cam='failure' if owner.startswith('Engine') else ('fan' if '_port_' in owner else 'wound')
        view.camera=scene.objects[cam]
        view.frame_set(1)
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    check_editable(data,out,blend,motion_probe)


def check_editable(data,out=OUT,blend=BLEND,motion_probe=probe):
    release=out/'release'
    path=release/blend.name
    controls=read(release/'controls.json')
    levels=read(release/'levels.json')
    specs=[]
    for i in (1,2):
        for row in levels['ship'][i]:
            specs.append(('LOD'+str(i)+' '+row['label'],row))
    for owner,lods in levels['caps'].items():
        for row in lods[1]:
            specs.append(('Far '+owner+' '+row['label'],row))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    scene,device=prev.setup()
    assert json.loads(bpy.data.texts['LF47_controls.json'].as_string())==controls
    assert len(bpy.data.collections['11   Hardpoints'].objects)==63
    # Hidden objects have no evaluated world matrix after a reload.
    bpy.data.collections['11   Hardpoints'].hide_viewport=False
    scene.frame_set(1)
    bpy.context.view_layer.update()
    for hp in controls['hardpoints']:
        ob=scene.objects[hp['name']]
        pt=lf.native(np.array(hp['values']['Position'])+data['origins'][hp['owner']])
        assert (ob.matrix_world.translation-pt).length<.00001,(ob.name,ob.matrix_world.translation,pt)
    for name,row in specs:
        me=scene.objects[name].data
        actual=extract_mesh(me,False)
        assert [m for m,t in actual]==[m for m,t in row['triangles']]
        x=np.array([t for m,t in actual])
        y=np.array([t for m,t in row['triangles']])
        assert np.allclose(x[:,:,:3],y[:,:,:3],atol=1.e-6)
        assert np.allclose(x[:,:,6:],y[:,:,6:],atol=1.e-6)
    survivors={}
    for owner,rows in data['caps'].items():
        labels=[r['label'] for r in data['objects'] if r['owner'].replace('sidepanel2_','sidepanel_')!=owner]
        labels.extend(owner+' '+r['label'] for r in rows)
        view=bpy.data.scenes['Loss   '+owner]
        assert sorted(labels)==sorted(o.name for o in view.objects if o.type=='MESH')
        survivors[owner]=sorted(labels)
    all_rows=list(data['objects'])
    for owner,rows in data['caps'].items():
        all_rows.extend(dict(r,label=owner+' '+r['label']) for r in rows)
    checks=lf.check_sources(scene,dict(objects=all_rows,materials=data['materials']))
    motion=motion_probe(scene,data)
    assert not motion['contacts']
    if 'rays' in motion:
        assert motion['rays']==read(out/'review.json')['rays']
    else:
        assert motion['through']==85
    for key,m in read(out/'motion.json').items():
        assert np.allclose(m,motion['motion'][key],atol=2e-6)
    write(release/'working.json',dict(sha256=lf.sha(path),path=str(path),device=device,
          source=lf.sha(blend),hardpoints=63,cmp=scene['cmp_sha256'],survivors=survivors,
          distant_meshes=len(specs),**checks))
    print('QA complete source',lf.sha(path),len(specs),'LOD meshes')


if __name__=='__main__':
    job=sys.argv[-1]
    if job=='save':
        working(source())
    if job=='recheck':
        reopened(source())
    if job=='check_editable':
        check_editable(source())
    if job in ('gallery','movie','levels','editable'):
        data=source()
        assert lf.sha(BLEND)==read(OUT/'review.json')['sha256']
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
        scene,device=prev.setup()
        if job=='gallery':
            gallery(scene,data)
        if job=='movie':
            movie(scene,data)
        if job=='levels':
            levels(scene,data)
        if job=='editable':
            editable(scene,data)
