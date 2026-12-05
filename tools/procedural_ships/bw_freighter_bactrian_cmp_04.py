"""BF28: hull-derived stern engine, narrow blue trim and forward model origin."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
from scipy.spatial import ConvexHull
import bw_freighter_bactrian_cmp_03 as previous

old,u,f,native,uv=previous.old,previous.u,previous.f,previous.native,previous.uv
ROOT,SOURCE=previous.ROOT,previous.OUT
OUT=SOURCE.parent/'bf28_cmp_04'
USER=OUT/'source/user_review_open.cmp'
USER_SHA='e786784772a0c7d753652e4d08dd835716eb82e9df62fbdfa0cd1a5a6e29aad3'
ORIGIN=np.array([0.,0.,(-4.865-2.55)/2])
DARK=previous.previous.DARK
TRIM=.065
SEAM,EXIT=8.17,10.245
CHANGED=[]


def dump(name,data):native.dump(OUT/name,data)


def outline_xy(points):
    points=np.unique(np.round(points[:,:2],7),axis=0)
    loop=points[ConvexHull(points).vertices]
    # Old UV cuts add nearly-collinear vertices; these are not hull corners.
    while len(loop)>3:
        for i in range(len(loop)):
            a,b,c=loop[i-1],loop[i],loop[(i+1)%len(loop)]
            ab,bc=b-a,c-b
            if abs(ab[0]*bc[1]-ab[1]*bc[0])<2e-6:
                loop=np.delete(loop,i,axis=0);break
        else:break
    center=(loop.min(0)+loop.max(0))/2
    order=np.argsort(np.arctan2(loop[:,1]-center[1],loop[:,0]-center[0]))
    return loop[order]


def engine(objects):
    core=next(e for e in objects if e['name']=='Continuous forebody | deeper cabin belly and lower chine')
    ts=u.triangles(core)
    ring=outline_xy(previous.previous.repair.section_points(ts,SEAM))
    before=outline_xy(previous.previous.repair.section_points(ts,SEAM-.15))
    # A previous UV triangle leaves an extra point on the preceding section.
    # Match the ten actual corner tracks; do not make it an engine facet.
    ids=np.linalg.norm(ring[:,None]-before[None,:],axis=-1).argmin(1)
    assert len(ring)==len(set(ids))==10
    before=before[ids]
    center=(ring.min(0)+ring.max(0))/2
    tangent=(ring-before)/.15
    target=center+(ring-center)*.80
    length=EXIT-SEAM
    fractions=np.array([0,.12,.27,.48,.72,1.])
    rings=[]
    for t in fractions:
        # Match the actual skin tangent at the join and ease into the short
        # nozzle. Nothing starts on a small pad inside a larger flat back wall.
        xy=(2*t**3-3*t**2+1)*ring+(t**3-2*t**2+t)*length*tangent+(-2*t**3+3*t**2)*target
        rings.append(np.c_[xy,np.full(len(xy),SEAM+t*length)])
    rings=np.array(rings)
    objects[:]=[e for e in objects if e['owner']!='main_engine']
    body=u.B();stripe_checks=[]
    perimeter=np.r_[0,np.cumsum(np.linalg.norm(np.roll(ring,-1,axis=0)-ring,axis=1))]
    for i in range(len(ring)):
        j=(i+1)%len(ring)
        along=u.normalize(np.r_[ring[j]-ring[i],0])
        profile=(rings[:,i]+rings[:,j])/2
        distance=np.r_[0,np.cumsum(np.linalg.norm(np.diff(profile,axis=0),axis=1))]
        for k in range(len(rings)-1):
            q=np.array([rings[k,i],rings[k,j],rings[k+1,j],rings[k+1,i]])
            outward=np.r_[q[:,:2].mean(0)-center,0]
            x=q@along
            if k==0:
                # Quiet painted continuation at the root, without a flange.
                y=np.array([distance[k],distance[k],distance[k+1],distance[k+1]])
                tex=np.c_[(x-(rings[0,i]@along)+perimeter[i])*.17+.05,y*.17+.52]
                material=u.P
            else:
                # A single physical U coordinate per whole facet keeps every
                # stripe straight across the existing triangulation.
                y=np.array([distance[k],distance[k],distance[k+1],distance[k+1]])
                tex=np.c_[(x-(rings[0,i]@along)+perimeter[i])*.43+.02,
                          .34+(y-distance[1])/(distance[-1]-distance[1])*.57]
                material=u.ENGINE
                stripe_checks.append(dict(facet=i,section=k,position=q,uv=tex,along=along))
            body.face(q,material,(0,0,1,1),normal=outward,uv=tex)
    old.add(objects,'Main engine | fitted hull continuation and ribbed nozzle',body,'main_engine')
    # Thick exit lip and a closed textured interior, using the same ten-sided
    # hull profile. No borrowed second engine core or detached collar remains.
    lip=u.B();inner= center+(ring-center)*.59
    mouth=np.c_[inner,np.full(len(ring),EXIT)]
    back=np.c_[center+(ring-center)*.54,np.full(len(ring),EXIT-.85)]
    for i in range(len(ring)):
        j=(i+1)%len(ring)
        q=np.array([rings[-1,i],rings[-1,j],mouth[j],mouth[i]])
        edge=u.normalize(rings[-1,j]-rings[-1,i]);across=np.cross([0,0,1],edge)
        tex=np.c_[q@edge,q@across]*.19+[.52,.62]
        lip.face(q,u.P,(0,0,1,1),normal=[0,0,1],uv=tex)
        q=np.array([mouth[i],mouth[j],back[j],back[i]])
        x=q@edge
        tex=np.c_[(x-x[0]+perimeter[i])*.43+.02,[.91,.91,.34,.34]]
        lip.face(q,u.ENGINE,(0,0,1,1),normal=-np.r_[q[:,:2].mean(0)-center,0],uv=tex)
    lip.face(back,uv.GRILL,(0,0,1,1),normal=[0,0,1],uv=(back[:,:2]-center)*.42+.5)
    old.add(objects,'Main engine | thick exit rim and lined interior',lip,'main_engine')
    cap=u.B()
    cap.face(rings[0],u.P,(0,0,1,1),normal=[0,0,-1],uv=ring*.16+[.5,.5])
    old.add(objects,'Main engine | closed mounting face',cap,'main_engine')
    CHANGED.extend(e['name'] for e in objects if e['owner']=='main_engine')
    report=dict(authoring_seam_z=SEAM,authoring_exit_z=EXIT,center_xy=center,
        body_section=ring,previous_section=before,matching_root_ring=rings[0],
        outer_rings=rings,inner_mouth=mouth,inner_back=back,
        seam_error=float(abs(rings[0,:,:2]-ring).max()),radial_exit_scale=.80,
        continuity='Hermite: actual hull position and incoming tangent; zero exit tangent',
        old_engine_removed=True,external_side_engines_unchanged=True)
    dump('engine_join.json',report);dump('engine_uv_check.json',stripe_checks)
    return report


def inset_parts(triangles,planes):
    """Split one surface into its inner field and a narrow outer border."""
    inner=[];border=[]
    for t in triangles:
        poly=t
        for plane in planes:
            border.extend(old.fan(old.clip(poly,plane,False)))
            poly=old.clip(poly,plane)
            if not len(poly):break
        inner.extend(old.fan(poly))
    return np.array(inner),np.array(border)


def edge_coordinates(ts,edge,loop):
    a,b=loop[edge],loop[(edge+1)%len(loop)]
    along=u.normalize(np.array([0,b[1]-a[1],b[0]-a[0]]))
    normal=u.normalize(sum(u.normal(t)*w for t,w in zip(ts,u.native.area(ts[:,:,:3]))))
    along=u.normalize(along-normal*(normal@along))
    across=np.cross(normal,along)
    return np.stack([ts[:,:,:3]@along,ts[:,:,:3]@across],-1)


def frame_uv(ts,loop,material,rows,label):
    # Partition only the actual border by its nearest edge. Never apply this
    # miter chart to the bed inside the frame.
    direction=np.roll(loop,-1,axis=0)-loop
    direction/=np.linalg.norm(direction,axis=1)[:,None]
    inward=np.c_[-direction[:,1],direction[:,0]]
    offsets=-np.sum(loop*inward,axis=1)
    for i in range(len(loop)):
        parts=[]
        for t in ts:
            poly=t
            for j in range(len(loop)):
                if i==j:continue
                delta=inward[i]-inward[j]
                poly=old.clip(poly,[0,delta[1],delta[0],offsets[i]-offsets[j]])
                if not len(poly):break
            parts.extend(old.fan(poly))
        if not parts:continue
        a=np.array(parts)
        # Thickness walls and ledges have different normals; share the edge
        # direction while unfolding each actual plane rather than flattening it.
        batches=defaultdict(list)
        for t in a:
            n=u.normal(t);batches[tuple(np.round(n,3))].append(t)
        for values in batches.values():
            a=np.array(values);xy=edge_coordinates(a,i,loop)
            if material==DARK:
                xy[:,:,1]-=xy[:,:,1].mean()
                a[:,:,6]=xy[:,:,0]*.15+.04
                a[:,:,7]=.925+xy[:,:,1]*.15
                rows[DARK].extend(a)
            else:
                # Calm pale edge band, with panel lines aligned to the rail.
                xy[:,:,1]-=xy[:,:,1].mean()
                a[:,:,6]=xy[:,:,0]*.17+.28
                a[:,:,7]=.10+xy[:,:,1]*.17
                rows[u.P].extend(a)


def flank_colours(objects):
    reports=[]
    for side in ('Port','Starboard'):
        e=next(e for e in objects if e['name']==side+' | Upper bevel frame and recessed quadrilateral')
        ts=u.triangles(e)
        points=np.unique(ts[:,:,[2,1]].reshape(-1,2).round(6),axis=0)
        loop=points[ConvexHull(points).vertices]
        # Remove collinear clipping vertices from the projected outside loop.
        while len(loop)>3:
            for i in range(len(loop)):
                a,b,c=loop[i-1],loop[i],loop[(i+1)%len(loop)]
                ab,bc=b-a,c-b
                if abs(ab[0]*bc[1]-ab[1]*bc[0])<1e-4:
                    loop=np.delete(loop,i,axis=0);break
            else:break
        equations=ConvexHull(loop).equations
        planes=np.c_[np.zeros(len(equations)),equations[:,1],equations[:,0],equations[:,2]+TRIM]
        rest,trim=inset_parts(ts,planes)
        bed,frame=inset_parts(rest,planes+np.array([0,0,0,.34-TRIM]))
        rows=defaultdict(list)
        frame_uv(trim,loop,DARK,rows,e['name']+' blue outer edge')
        frame_uv(frame,loop,u.P,rows,e['name']+' pale frame')
        # Restore the whole backing to machinery/brown, including the region
        # wrongly marked graphite by CMP/02's depth heuristic.
        if len(bed):
            xy=np.stack([bed[:,:,2],bed[:,:,1]*1.081],-1)
            uv.patch_grid(bed,xy,u.D,[(.015,.405,.405,.685),(.415,.405,.81,.685)],0,.16,rows,e['name']+' bed')
        e['groups']=u.groups(rows);CHANGED.append(e['name'])
        areas={g['material']:float(u.native.area(np.array(g['corners'])[:,:,:3]).sum()) for g in e['groups']}
        blue=areas[DARK]/sum(areas.values())
        assert blue<.22,blue
        reports.append(dict(object=e['name'],trim_width=TRIM,blue_area_fraction=blue,material_areas=areas))
        # The short diagonal branch should also be pale, with the original
        # deep ventilation chamber retained behind it.
        e=next(e for e in objects if e['name']==side+' | Deep aft ventilation chamber')
        for g in e['groups']:
            if g['material']==DARK:g['material']=u.PANEL
        CHANGED.append(e['name'])
    dump('flank_material_check.json',reports)


def rebase_joints(nodes):
    cons=f.mesh.child(f.mesh.child(nodes[0],'Cmpnd'),'Cons')
    for node in cons.children:
        kind=node.name.lower();size={'fix':176,'pris':208,'rev':208}[kind]
        raw=bytearray(node.blob)
        for at in range(0,len(raw),size):
            v=np.frombuffer(raw,'<f4',(size-128)//4,at+128).copy()
            if kind=='fix':v[:3]+=v[3:12].reshape(3,3)@ORIGIN-ORIGIN
            else:
                v[:3]-=ORIGIN;v[3:6]-=ORIGIN
            raw[at+128:at+size]=v.tobytes()
        node.blob=bytes(raw)


def hardpoints(nodes,join):
    hp=copy.deepcopy(old.controls.extract(USER)['hardpoints'])
    changes=[]
    for h in hp:
        p=np.array(h['values']['Position']);before=p.copy()
        if h['owner']=='main_engine':
            # Preserve the user's polar placement on the nozzle, with the
            # main exhaust/glow aligned to the new hull-derived mouth.
            if h['name'] in ('HpEngine03','HpEngineGlow'):
                p=np.r_[join['center_xy'],EXIT]
            else:
                z=(p[2]-8.14)/2.075
                p[0]*=1.48;p[1]=join['center_xy'][1]+(p[1]-1.05)*1.48
                p[2]=SEAM+z*(EXIT-SEAM)
        if h['name']=='DpMainEngine01':p=np.r_[join['center_xy'],8.145]
        if np.max(abs(p-before))>1e-7:changes.append(dict(name=h['name'],before=before,after_before_rebase=p.copy()))
        p=(p-ORIGIN).astype('<f4')
        h['values']['Position']=p.tolist()
        node=old.controls.decode(h['tree']);f.mesh.child(node,'Position').blob=p.tobytes()
        h['tree']=old.controls.encode(node)
        h['method']='Uniform origin change; main-engine HP fitted to new hull-derived nozzle' if h['owner']=='main_engine' else 'User placement preserved relative to ship; only coordinate origin changed'
    for file,owner in f.component_map(nodes).items():
        part=f.mesh.child(nodes[0],file)
        part.children=[n for n in part.children if n.name.lower()!='hardpoints']
        kinds=[]
        for kind in ('Fixed','Revolute'):
            entries=[old.controls.decode(h['tree']) for h in hp if h['owner']==owner and h['kind']==kind]
            if entries:kinds.append(f.folder(kind,*entries))
        if kinds:part.children.append(f.folder('Hardpoints',*kinds))
    dump('hardpoint_proposal.json',hp);dump('engine_hardpoint_changes.json',changes)
    return hp


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    assert u.digest(SOURCE/'bw_pir_freighter_review_open.cmp')==USER_SHA,'Reconcile user edits'
    (OUT/'source').mkdir(exist_ok=True,parents=True)
    if not USER.exists():shutil.copyfile(SOURCE/'bw_pir_freighter_review_open.cmp',USER)
    assert u.digest(USER)==USER_SHA
    if (OUT/'manifest.json').exists():
        for e in json.loads((OUT/'manifest.json').read_text('utf8'))['exports']:
            assert u.digest(OUT/e['path'].split('/')[-1])==e['sha256'],'Output was manually edited'
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'))
    join=engine(data['objects']);flank_colours(data['objects'])
    for e in data['objects']:
        for g in e['groups']:
            t=np.array(g['corners']);t[:,:,:3]-=ORIGIN
            pts=t[:,:,:3].astype('<f4').astype(float)
            keep=np.linalg.norm(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]),axis=1)>1e-8
            g['corners']=t[keep]
        e['groups']=[g for g in e['groups'] if len(g['corners'])]
    data['triangles']=sum(len(g['corners']) for e in data['objects'] for g in e['groups'])
    data['cmp04']=dict(changed_objects=CHANGED,origin_offset=ORIGIN,source_sha256=u.digest(SOURCE/'geometry.json'))
    dump('geometry.json',data);shutil.copyfile(SOURCE/'materials.json',OUT/'materials.json')
    header,nodes=f.mesh.read_tree((SOURCE/'bw_pir_freighter_animated.cmp').read_bytes())
    rebase_joints(nodes);hp=hardpoints(nodes,join)
    world=defaultdict(list)
    for e in data['objects']:world[e['owner']].extend(e['groups'])
    world={n:f.merge(gs) for n,gs in world.items()}
    exports=[]
    for file,animated in [('bw_pir_freighter_review_open.cmp',False),('bw_pir_freighter_animated.cmp',True)]:
        exports.append(previous.export(header,nodes,world,('Sc_extend wing',0),OUT/file,animated))
    opened=copy.deepcopy(world);static=copy.deepcopy(nodes)
    for owner,groups in opened.items():
        if owner.startswith('baydoor'):
            side=1 if owner=='baydoor01_lod1' else -1
            for g in groups:g['corners'][:,:,:3]+=[side*1.42,.19,0]
    f.mesh.child(f.mesh.child(static[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(
        old.joint('Root',n,'Fix') for n in f.component_map(static).values() if n!='Root'))]
    static[0].children=[n for n in static[0].children if n.name.lower()!='animation']
    exports.append(previous.export(header,static,opened,('Sc_extend wing',0),OUT/'bw_pir_freighter_review_bay_open.cmp'))
    dump('authoring_controls.json',old.controls.extract(OUT/'bw_pir_freighter_animated.cmp'))
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)};audit=native.reference.a.full
    joints=audit.constructs(flat);dump('rig.json',dict(joints=joints,channels=audit.channels(flat,joints)))
    dump('manifest.json',dict(stage='BF28 CMP/04: continuous stern, selective blue trim, forward origin',
        source_geometry_sha256=u.digest(SOURCE/'geometry.json'),source_user_cmp_sha256=USER_SHA,
        geometry_sha256=u.digest(OUT/'geometry.json'),shared_mat=str(native.MAT),shared_mat_sha256=u.digest(native.MAT),
        exports=exports,hardpoints=len(hp),origin_offset=ORIGIN,installed=False,lods=1,sur=False,damage=False,wire=False))
    print('EXPORTED',data['triangles'],'triangles',len(hp),'HP',flush=True)


if __name__=='__main__':main()
