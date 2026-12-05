"""BF28: varied flank panels and a symmetric, tightly tapered stern nozzle."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
import bw_freighter_bactrian_cmp_04 as previous

old,u,f,native,uv=previous.old,previous.u,previous.f,previous.native,previous.uv
ROOT,SOURCE=previous.ROOT,previous.OUT
OUT=SOURCE.parent/'bf28_cmp_05'
USER=OUT/'source/user_review_open.cmp'
USER_SHA='d456f156a04732eed52b1be21b47ca59a870d43d5bd5eb5918a4881c45eb00a8'
ORIGIN=previous.ORIGIN
AXIS=.21
START=6.32
SEAM,EXIT=previous.SEAM,previous.EXIT
CHANGED=[]


def dump(name,data):native.dump(OUT/name,data)


def poly_section(ts,z):
    return previous.outline_xy(previous.previous.previous.repair.section_points(ts,z))


def lower_chain(loop):
    """Right waist, lower corners, left waist; preserve every actual corner."""
    points=[]
    for a,c in zip(loop,np.roll(loop,-1,axis=0)):
        if a[1]<AXIS-1e-7:points.append(a)
        if (a[1]-AXIS)*(c[1]-AXIS)<0:
            points.append(a+(c-a)*(AXIS-a[1])/(c[1]-a[1]))
    points=np.unique(np.round(points,7),axis=0)
    return points[np.argsort(-np.arctan2(np.minimum(points[:,1]-AXIS,-1e-9),points[:,0]))]


def upper_mirror(loop):
    a=loop.copy();a[:,1]=2*AXIS-a[:,1]
    return lower_chain(a)


def parameter(loop):
    p=np.r_[0,np.cumsum(np.linalg.norm(np.diff(loop,axis=0),axis=1))]
    return p/p[-1]


def interpolate(loop,p):
    return np.stack([np.interp(p,parameter(loop),loop[:,i]) for i in range(2)],-1)


def symmetric_section(loop):
    upper=loop[loop[:,1]>AXIS].copy()
    lower=upper.copy();lower[:,1]=2*AXIS-lower[:,1]
    return previous.outline_xy(np.r_[upper,lower])


def stern(objects):
    core=next(e for e in objects if e['name'].startswith('Continuous forebody'))
    ts=u.triangles(core);ts[:,:,:3]+=ORIGIN
    zs=[START,6.6,6.8,7.2,7.6,SEAM]
    sections=[poly_section(ts,z) for z in zs]
    original=[lower_chain(s) for s in sections]
    # The upper core starts behind the roof return. Use the final symmetric
    # profile until a full upper section exists; its weight is zero at START.
    root=symmetric_section(sections[-1])
    target=[upper_mirror(s) if s[:,1].max()>2 else lower_chain(root) for s in sections]
    p=np.unique(np.round(np.concatenate([parameter(s) for s in original+target]),9))
    rings=[]
    for z,a,c in zip(zs,original,target):
        w=np.clip((z-START)/(SEAM-START),0,1);w=w*w*(3-2*w)
        xy=interpolate(a,p)*(1-w)+interpolate(c,p)*w
        rings.append(np.c_[xy,np.full(len(xy),z)])
    # Remove only the lower stern skin, leaving the accepted upper flank and
    # service pockets intact. The replacement shares the cut and waist edges.
    rows=defaultdict(list)
    for g in core['groups']:
        for t in np.array(g['corners']):
            t[:,:3]+=ORIGIN
            front=old.clip(t,[0,0,1,-START]);aft=old.clip(t,[0,0,-1,START])
            upper=old.clip(aft,[0,-1,0,AXIS])
            rows[g['material']].extend(old.fan(front));rows[g['material']].extend(old.fan(upper))
    skin=u.B()
    chart_width=np.mean([np.linalg.norm(np.diff(r,axis=0),axis=1).sum() for r in rings])
    for a,c in zip(rings,rings[1:]):
        for i in range(len(p)-1):
            q=np.array([a[i],a[i+1],c[i+1],c[i]])
            n=np.r_[q[:,:2].mean(0)-[0,AXIS],0]
            tex=np.c_[q[:,2]*.16+.2,np.array([p[i],p[i+1],p[i+1],p[i]])*chart_width*.16+.1]
            for ids in ([0,1,2],[0,2,3]):
                tri=q[ids]
                if np.linalg.norm(np.cross(tri[1]-tri[0],tri[2]-tri[0]))>1e-7:
                    skin.face(tri,u.P,(0,0,1,1),normal=n,uv=tex[ids])
    for g in skin.groups():rows[g['material']].extend(g['corners'])
    core['groups']=u.groups(rows);CHANGED.append(core['name'])
    # All rows above were temporarily authored in the old coordinate frame.
    for g in core['groups']:
        a=np.array(g['corners']);a[:,:,:3]-=ORIGIN;g['corners']=a
    bulk=next(e for e in objects if e['name']=='Hull | main engine receiving bulkhead')
    cap=u.B();q=np.c_[root,np.full(len(root),8.145)]
    cap.face(q,u.D,(0,0,1,1),normal=[0,0,1],uv=root*.17+[.45,.35])
    groups=cap.groups()
    for g in groups:g['corners'][:,:,:3]-=ORIGIN
    bulk['groups']=groups;CHANGED.append(bulk['name'])
    dump('stern_join.json',dict(axis_y=AXIS,authoring_start_z=START,root=root,
        lower_rings=rings,parameter=p,original_start=original[0],root_bottom=float(root[:,1].min()),
        old_bottom=float(sections[-1][:,1].min()),new_top=float(root[:,1].max())))
    return root


def engine(objects,ring):
    objects[:]=[e for e in objects if e['owner']!='main_engine']
    center=np.array([0,AXIS]);target=center+(ring-center)*[.64,.66]
    ts=np.array([0,.12,.32,.65,1.]);rings=[]
    # A straight strong taper echoes the original BW engine. The first short
    # panel band carries the hull into the nozzle without a projecting collar.
    for t in ts:rings.append(np.c_[ring*(1-t)+target*t,np.full(len(ring),SEAM+t*(EXIT-SEAM))])
    rings=np.array(rings);body=u.B();checks=[]
    for i in range(len(ring)):
        j=(i+1)%len(ring);along=u.normalize(np.r_[ring[j]-ring[i],0])
        phase=.08 if i%2 else .31
        for k in range(len(ts)-1):
            q=np.array([rings[k,i],rings[k,j],rings[k+1,j],rings[k+1,i]])
            x=q@along
            tex=np.c_[(x-(rings[0,i]@along))*.74+phase,[ts[k],ts[k],ts[k+1],ts[k+1]]]
            body.face(q,u.ENGINE,(0,0,1,1),normal=np.r_[q[:,:2].mean(0)-center,0],uv=tex)
            checks.append(dict(facet=i,position=q,uv=tex,along=along))
    # Retail has a fine light lip, a broad dark panel128 annulus, then an
    # inset panel256 mechanical wall. Reuse that material hierarchy directly.
    rim=u.B();outer=rings[-1];border=np.c_[center+(target-center)*.96,np.full(len(ring),EXIT)]
    mouth=np.c_[center+(target-center)*.59,np.full(len(ring),EXIT-.035)]
    back=mouth.copy();back[:,2]=EXIT-.76
    for i in range(len(ring)):
        j=(i+1)%len(ring);edge=u.normalize(outer[j]-outer[i])
        for a,c,mat in [(outer,border,u.P),(border,mouth,u.PD)]:
            q=np.array([a[i],a[j],c[j],c[i]])
            tex=np.c_[.37+(q@edge-a[i]@edge)*.35,[.006,.006,.232,.232]]
            rim.face(q,mat,(0,0,1,1),normal=[0,0,1],uv=tex)
        q=np.array([mouth[i],mouth[j],back[j],back[i]])
        tex=np.c_[.805+(q@edge-mouth[i]@edge)*.26,[.087,.087,.405,.405]]
        rim.face(q,u.D,(0,0,1,1),normal=-np.r_[q[:,:2].mean(0)-center,0],uv=tex)
    rim.face(back,uv.GRILL,(0,0,1,1),normal=[0,0,1],uv=(back[:,:2]-center)*.46+.5)
    cap=u.B();cap.face(rings[0],u.P,(0,0,1,1),normal=[0,0,-1],uv=ring*.16+.5)
    for name,builder in [('Main engine | symmetric tapered shell',body),('Main engine | native dark rim and recessed nozzle',rim),('Main engine | closed mounting face',cap)]:
        groups=builder.groups()
        for g in groups:g['corners'][:,:,:3]-=ORIGIN
        objects.append(dict(name=name,owner='main_engine',category='Prototype mechanism',groups=groups));CHANGED.append(name)
    dump('engine_join.json',dict(axis_y=AXIS,authoring_seam_z=SEAM,authoring_exit_z=EXIT,
        body_section=ring,outer_rings=rings,inner_mouth=mouth,inner_back=back,
        exit_scale=[.64,.66],mouth_scale=.59,center_xy=center,
        native_materials=['pir_bw_engine','pir_bw_panel_128','pir_bw_panel_128D','pir_bw_panel_256D','engine_grill01']))
    dump('engine_uv_check.json',checks)


def chart(ts,lo,hi,box):
    xy=np.stack([ts[:,:,2]+ORIGIN[2],ts[:,:,1]],-1)
    lo,hi=np.array(lo),np.array(hi);box=np.array(box)
    ts[:,:,6:]=box[:2]+(xy-lo)/(hi-lo)*(box[2:]-box[:2])
    return ts


def flank(objects):
    # Individual atlas placements, with no cycling two-crop checkerboard.
    # Heights and materials separate the upper recessed field from the lower
    # service band. Adjacent columns never repeat the same machinery motif.
    layouts=[('Upper bevel frame and recessed quadrilateral',[u.D],
        [-7.4,-4.75,-1.7,1.3],(2.48,4.6),
        [(.56,.13,.99,.42),(.25,.405,.78,.685),(.015,.13,.55,.42)]),
        ('Lower inset wall beneath the upper return',[u.D,u.PANEL],
        [-7.4,-5.35,-3.4,-1.3],(1.1,2.48),
        [(.46,.13,.81,.39),(.035,.43,.45,.70),(.48,.70,.98,.97)])]
    report=[]
    for side in ('Port','Starboard'):
        for suffix,materials,cuts,ys,boxes in layouts:
            e=next(e for e in objects if e['name']==side+' | '+suffix)
            rows=defaultdict(list)
            for g in e['groups']:
                if g['material'] not in materials:rows[g['material']].extend(g['corners']);continue
                for i,box in enumerate(boxes):
                    a,c=cuts[i]-ORIGIN[2],cuts[i+1]-ORIGIN[2];parts=[]
                    for t in np.array(g['corners']):
                        p=old.clip(t,[0,0,-1,a]);p=old.clip(p,[0,0,1,-c]);parts.extend(old.fan(p))
                    if parts:
                        rows[g['material']].extend(chart(np.array(parts),(cuts[i],ys[0]),(cuts[i+1],ys[1]),box))
            before=sum(u.native.area(np.array(g['corners'])[:,:,:3]).sum() for g in e['groups'])
            e['groups']=u.groups(rows)
            after=sum(u.native.area(np.array(g['corners'])[:,:,:3]).sum() for g in e['groups'])
            assert abs(before-after)<1e-5,(e['name'],before,after)
            CHANGED.append(e['name']);report.append(dict(object=e['name'],cuts=cuts,heights=ys,crops=boxes,area_error=after-before))
    dump('flank_uv_layout.json',report)


def hardpoints(nodes):
    hp=copy.deepcopy(old.controls.extract(USER)['hardpoints']);changes=[]
    for h in hp:
        if h['owner']!='main_engine' and h['name']!='DpMainEngine01':continue
        before=np.array(h['values']['Position']);p=before.copy()
        if h['name'] in ('HpEngine03','HpEngineGlow','DpMainEngine01'):p[1]=AXIS
        else:
            p[0]*=.8;p[1]=AXIS+(p[1]-1.314)*1.25
        if np.max(abs(p-before))>1e-7:changes.append(dict(name=h['name'],before=before,after=p))
        p=p.astype('<f4');h['values']['Position']=p.tolist()
        node=old.controls.decode(h['tree']);f.mesh.child(node,'Position').blob=p.tobytes();h['tree']=old.controls.encode(node)
    for file,owner in f.component_map(nodes).items():
        part=f.mesh.child(nodes[0],file);part.children=[n for n in part.children if n.name.lower()!='hardpoints'];kinds=[]
        for kind in ('Fixed','Revolute'):
            entries=[old.controls.decode(h['tree']) for h in hp if h['owner']==owner and h['kind']==kind]
            if entries:kinds.append(f.folder(kind,*entries))
        if kinds:part.children.append(f.folder('Hardpoints',*kinds))
    for h in hp:h['method']='CMP04 user source; engine center follows symmetric nozzle' if h['owner']=='main_engine' else 'Preserved current user placement'
    dump('hardpoint_proposal.json',hp);dump('engine_hardpoint_changes.json',changes)
    return hp


def export(header, nodes, world, pose, dest, animated=False):
    """Existing exporter with transform-only cargo parents kept meshless."""
    names=f.component_map(nodes)
    helpers={k:v for k,v in names.items() if v.endswith('_lift')}
    # Export real meshes through the established read-back checked path.
    # Removing a helper from Cmpnd here would break the child transforms, so
    # first calculate local meshes with the complete original hierarchy.
    tr,_=f.audit.transforms(nodes,pose)
    local={}
    for file,name in names.items():
        if file in helpers:continue
        r,t=tr[file.lower()];groups=copy.deepcopy(world[name])
        for g in groups:
            g['corners'][:,:,:3]=(g['corners'][:,:,:3]-t)@r
            g['corners'][:,:,3:6]=g['corners'][:,:,3:6]@r
        local[file]=groups
    out=native.codec.normalized_tree(nodes)
    cmpnd=f.mesh.child(out[0],'Cmpnd');children=cmpnd.children
    cmpnd.children=[c for c in children if c.name=='Cons' or f.mesh.string(f.mesh.child(c,'File name').blob) not in helpers]
    f.write_geometry(out,[local])
    cmpnd.children=children
    for file in helpers:
        part=f.mesh.child(out[0],file)
        part.children=[c for c in part.children if c.name.lower() not in ('multilevel','vmeshpart','vmeshwire')]
        # A nonempty node with a conventional hardpoint folder is a valid
        # transform-only archetype; there is no hidden stand-in geometry.
        if not part.children:part.children=[f.folder('Hardpoints',f.folder('Fixed'))]
    if not animated:
        records=[]
        for file,name in names.items():
            if name=='Root':continue
            r,t=tr[file.lower()]
            records.append(b'Root\0'.ljust(64,b'\0')+name.encode().ljust(64,b'\0')+np.r_[t,r.reshape(-1)].astype('<f4').tobytes())
        f.mesh.child(cmpnd,'Cons').children=[f.mesh.Node('Fix',b''.join(records))]
        out[0].children=[n for n in out[0].children if n.name.lower()!='animation']
    for path,n in f.mesh.walk(out):
        if path.lower().endswith('/switch2'):n.blob=np.array([0,10000],'<f4').tobytes()
    salt,mapping=native.salt_private(out)
    dest.write_bytes(f.mesh.write_tree(header,out))
    _,check=f.mesh.read_tree(dest.read_bytes())
    cm=f.mesh.child(check[0],'Cmpnd')
    cm.children=[c for c in cm.children if c.name=='Cons' or not f.mesh.string(f.mesh.child(c,'Object name').blob).endswith('_lift')]
    decoded=f.local_geometry(check);newnames=f.component_map(check)
    expected={names[k]:{g['material']:g['corners'] for g in f.merge(gs)} for k,gs in local.items()}
    error=0;counts={}
    for file,groups in decoded.items():
        name=newnames[file];counts[name]=sum(len(g['corners']) for g in groups)
        for g in groups:
            target=expected[name][g['material']]
            assert g['corners'].shape==target.shape,(name,g['corners'].shape,target.shape)
            error=max(error,float(abs(g['corners']-target).max()))
    # UV-only splits stay within even the worst-case 16-bit vertex budget.
    assert error<1e-5 and all(0<n and n*3<65535 for n in counts.values()),(error,counts)
    return dict(path=dest.as_posix(),sha256=u.digest(dest),salt=salt,resources=mapping,
        triangles=counts,readback_max_float_error=error,animated=animated,embedded_materials=False,
        transform_only_components=list(helpers.values()))


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    assert u.digest(SOURCE/'bw_pir_freighter_review_open.cmp')==USER_SHA,'Reconcile user edits'
    (OUT/'source').mkdir(parents=True,exist_ok=True)
    if not USER.exists():shutil.copyfile(SOURCE/'bw_pir_freighter_review_open.cmp',USER)
    assert u.digest(USER)==USER_SHA
    if (OUT/'manifest.json').exists():
        for e in json.loads((OUT/'manifest.json').read_text('utf8'))['exports']:
            assert u.digest(OUT/e['path'].split('/')[-1])==e['sha256'],'Output was manually edited'
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'))
    root=stern(data['objects']);engine(data['objects'],root);flank(data['objects'])
    for e in data['objects']:
        for g in e['groups']:
            t=np.array(g['corners']);p=t[:,:,:3].astype('<f4').astype(float)
            keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-8
            g['corners']=t[keep]
        e['groups']=[g for g in e['groups'] if len(g['corners'])]
    data['triangles']=sum(len(g['corners']) for e in data['objects'] for g in e['groups'])
    data['cmp05']=dict(changed_objects=CHANGED,origin_preserved=True)
    dump('geometry.json',data);shutil.copyfile(SOURCE/'materials.json',OUT/'materials.json')
    header,nodes=f.mesh.read_tree((SOURCE/'bw_pir_freighter_animated.cmp').read_bytes());hp=hardpoints(nodes)
    world=defaultdict(list)
    for e in data['objects']:world[e['owner']].extend(e['groups'])
    world={n:f.merge(gs) for n,gs in world.items()};exports=[]
    for file,animated in [('bw_pir_freighter_review_open.cmp',False),('bw_pir_freighter_animated.cmp',True)]:
        exports.append(export(header,nodes,world,('Sc_extend wing',0),OUT/file,animated))
    opened=copy.deepcopy(world);static=copy.deepcopy(nodes)
    for owner,groups in opened.items():
        if owner.startswith('baydoor'):
            side=1 if owner=='baydoor01_lod1' else -1
            for g in groups:g['corners'][:,:,:3]+=[side*1.42,.19,0]
    f.mesh.child(f.mesh.child(static[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(old.joint('Root',n,'Fix') for n in f.component_map(static).values() if n!='Root'))]
    static[0].children=[n for n in static[0].children if n.name.lower()!='animation']
    exports.append(export(header,static,opened,('Sc_extend wing',0),OUT/'bw_pir_freighter_review_bay_open.cmp'))
    dump('authoring_controls.json',old.controls.extract(OUT/'bw_pir_freighter_animated.cmp'))
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)};audit=native.reference.a.full
    joints=audit.constructs(flat);dump('rig.json',dict(joints=joints,channels=audit.channels(flat,joints)))
    dump('manifest.json',dict(stage='BF28 CMP/05: symmetric lower stern and varied flank UV',source_geometry_sha256=u.digest(SOURCE/'geometry.json'),
        source_user_cmp_sha256=USER_SHA,geometry_sha256=u.digest(OUT/'geometry.json'),shared_mat=str(native.MAT),shared_mat_sha256=u.digest(native.MAT),
        exports=exports,hardpoints=len(hp),origin_preserved=True,installed=False,lods=1,sur=False,damage=False,wire=False))
    print('EXPORTED',data['triangles'],'triangles',len(hp),'HP',flush=True)


if __name__=='__main__':main()
