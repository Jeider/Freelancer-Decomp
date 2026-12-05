"""Bactrian review: translating hold leaves, connected rails and main_engine."""
import copy
import json
import shutil
import struct
from collections import defaultdict

import numpy as np
from scipy.spatial import ConvexHull

import bw_freighter_bactrian_cmp_01 as old
import bw_freighter_bactrian_03_uv as uv
import bw_freighter_bactrian_04 as repair

u, f, native = old.u, old.f, old.native
ROOT, SOURCE = old.ROOT, old.OUT
OUT = SOURCE.parent / 'bf28_cmp_02'
USER = OUT / 'source/user_review_open.cmp'
USER_SHA = '1f0bd961f6ea107cd84fff1a62952f9ec148f95ea72c603256f5c834cdb21c61'
P, DARK, PANEL = old.P, old.HOLD, old.PANEL
LIFT, SLIDE = .42, 1.0
ZS = [-4.865, -2.55, -1.80, -.32, 1.05, 3.855]
YS = [5.8, 5.8, 5.0, 5.0, 5.8, 5.8]
ENGINE_SEAM = 8.17
CHANGES = []


def dump(name, data):
    native.dump(OUT / name, data)


def box(builder, lo, hi, material=DARK):
    a,b,c=lo;d,e,fz=hi
    rings=[np.array([[a,b,z],[d,b,z],[d,e,z],[a,e,z]]) for z in (c,fz)]
    native.loft(builder,rings,material=material)


def strip(builder, a, b, normal, material=DARK):
    """One physical-length chart across the complete rail, including turns."""
    length=0
    for i in range(len(a)-1):
        q=np.array([a[i],a[i+1],b[i+1],b[i]])
        step=(np.linalg.norm(a[i+1]-a[i])+np.linalg.norm(b[i+1]-b[i]))/2
        widths=[np.linalg.norm(a[i]-b[i]),np.linalg.norm(a[i+1]-b[i+1])]
        xy=np.array([[length,0],[length+step,0],[length+step,widths[1]],[length,widths[0]]])
        builder.face(q,material,(0,0,1,1),normal=normal,uv=xy*.18+[.02,.87])
        length+=step


def cargo(objects):
    # Replace the incomplete former skins and hinge sockets, retaining the
    # approved upper leaf textures and recessed mechanical panels.
    objects[:]=[e for e in objects if not ('cargo leaf inward' in e['name'] or
        'cargo lift shoes' in e['name'] or e['name'].startswith('Cargo |'))]
    original=json.loads((old.SOURCE/'geometry.json').read_text('utf8'))
    lookup={e['name']:e for e in original['objects']}
    for e in objects:
        if e['name'].endswith('Upper shoulder | Inner bevel'):
            e['groups']=copy.deepcopy(lookup[e['name']]['groups'])
            CHANGES.append(e['name'])
    for side,label,door in ((-1,'Port','baydoor02_lod1'),(1,'Starboard','baydoor01_lod1')):
        b=u.B()
        inner,outer=side*.012,side*1.10
        top_outer=side*1.268
        # A continuous closed underside follows every valley turn. The wells
        # above it remain part of the same leaf, with no gaps at the ends.
        for z0,z1,y0,y1 in zip(ZS,ZS[1:],YS,YS[1:]):
            q=[[inner,y0-.17,z0],[outer,y0-.17,z0],[outer,y1-.17,z1],[inner,y1-.17,z1]]
            old.face(b,q,[0,-1,(y1-y0)/(z1-z0)],DARK,.25)
            for x,xt,nx in ((inner,inner,-side),(outer,top_outer,side)):
                old.face(b,[[x,y0-.17,z0],[x,y1-.17,z1],[xt,y1,z1],[xt,y0,z0]], [nx,0,0],P)
        for z,y,nz in ((ZS[0],YS[0],-1),(ZS[-1],YS[-1],1)):
            old.face(b,[[inner,y-.17,z],[outer,y-.17,z],[top_outer,y,z],[inner,y,z]],[0,0,nz],P)
        old.add(objects,label+' | cargo closed underside and end walls',b,door,'Cargo interior')

        carrier='bf28_cargo_'+('port' if side<0 else 'star')+'_lift'
        rails=u.B();shoes=u.B();posts=u.B()
        for z in (-4.55,3.54):
            # The full horizontal rail remains beneath the sliding shoe at
            # every phase. Its diagonal telescopic leg engages a fixed sleeve.
            xs=sorted((side*.72,side*3.00))
            box(rails,[xs[0],5.84,z-.075],[xs[1],5.94,z+.075],DARK)
            xx=side*.92
            # An inverted U saddle grips the rail without intersecting it.
            box(shoes,[xx-.14,5.965,z-.13],[xx+.14,6.005,z+.13],P)
            for zz in (z-.105,z+.105):
                box(shoes,[xx-.14,5.79,zz-.025],[xx+.14,5.985,zz+.025],P)
            # A diagonal solid piston attached to the rail, inside a truly
            # hollow stationary sleeve; these are visible mechanical members.
            direction=np.array([side,1,0])/np.sqrt(2)
            transverse=np.array([side,-1,0])/np.sqrt(2)
            center=np.array([side*2.83,5.84,z])
            def ring(t,r):
                p=center+direction*t
                return np.array([p+transverse*a+[0,0,c] for a,c in ((-r,-r),(r,-r),(r,r),(-r,r))])
            native.loft(rails,[ring(-.95,.055),ring(0,.055)],material=P)
            # Even fully raised, 0.12 of the piston is still in its sleeve.
            outer=[ring(-1.04,.105),ring(-.23,.105)]
            inner=[ring(-1.04,.069),ring(-.23,.069)]
            native.loft(posts,outer,material=DARK,caps=False)
            native.bridge(posts,inner[0],inner[1],PANEL,inward=True)
            native.bridge(posts,outer[0],inner[0],P,normal=-direction)
            native.bridge(posts,outer[1],inner[1],P,normal=direction)
            # Broad root enters the existing shoulder. It is fixed to crown.
            root=center-direction*1.04
            box(posts,root+[-.18,-.34,-.16],root+[.18,-.02,.16],DARK)
            # Cut the true bore through the shoulder underneath its sleeve.
            # The sleeve walls surround this opening, so there is no loose slit.
            h=ConvexHull(np.vstack((ring(-1.04,.074),ring(.02,.074))))
            planes=np.unique(h.equations.round(9),axis=0)
            for entry in objects:
                if entry['owner']!='bf28_crown_lod1':
                    continue
                before=sum(len(g['corners']) for g in entry['groups'])
                groups=old.subtract(entry['groups'],planes)
                if before!=sum(len(g['corners']) for g in groups):
                    entry['groups']=groups
                    CHANGES.append(entry['name'])
        old.add(objects,label+' | cargo transverse lifting rails',rails,carrier)
        old.add(objects,label+' | cargo sliding saddles',shoes,door)
        old.add(objects,label+' | cargo fixed telescopic sleeves',posts,'bf28_crown_lod1')

    # Closed, inward-facing hold with thickness and a connected upper coaming.
    b=u.B()
    hz=[ZS[0]-.015]+ZS[1:-1]+[ZS[-1]+.015]
    old.face(b,[[-1.28,2.50,hz[0]],[1.28,2.50,hz[0]],[1.28,2.50,hz[-1]],[-1.28,2.50,hz[-1]]],[0,1,0],DARK,.25)
    old.face(b,[[-1.31,2.46,hz[0]],[1.31,2.46,hz[0]],[1.31,2.46,hz[-1]],[-1.31,2.46,hz[-1]]],[0,-1,0],DARK,.25)
    for side in (-1,1):
        for z0,z1,y0,y1 in zip(hz,hz[1:],YS,YS[1:]):
            q=np.array([[side*1.28,2.50,z0],[side*1.28,2.50,z1],[side*1.28,y1-.015,z1],[side*1.28,y0-.015,z0]])
            old.face(b,q,[-side,0,0],DARK,.25)
            outer=q.copy();outer[:,0]+=side*.03;outer[:2,1]=2.46
            old.face(b,outer,[side,0,0],DARK,.25)
            old.face(b,[q[2],q[3],outer[3],outer[2]],[0,1,0],P)
            # Rim reaches the fixed shoulder rather than ending in empty air.
            old.face(b,[[side*1.28,y0-.015,z0],[side*1.28,y1-.015,z1],
                        [side*1.35,y1-.067,z1],[side*1.35,y0-.067,z0]],[0,1,0],P)
        # Ends have inward and outward skins and a top edge.
    for z,y,nz in ((hz[0],YS[0],1),(hz[-1],YS[-1],-1)):
        q=np.array([[-1.28,2.50,z],[1.28,2.50,z],[1.28,y-.015,z],[-1.28,y-.015,z]])
        old.face(b,q,[0,0,nz],DARK,.25)
        outer=q.copy();outer[:,2]-=nz*.015;outer[:2,1]=2.46
        old.face(b,outer,[0,0,-nz],DARK,.25)
        old.face(b,[q[2],q[3],outer[3],outer[2]],[0,1,0],P)
    old.add(objects,'Cargo | continuous closed hold and coaming',b,'Root','Cargo interior')


def dark_frames(objects):
    for side in ('Port','Starboard'):
        sign=-1 if side=='Port' else 1
        e=next(e for e in objects if e['name']==side+' | Upper bevel frame and recessed quadrilateral')
        ts=u.triangles(e)
        # The bed is 0.234 deeper than the parallel outer ledge. Measure the
        # actual loft at each Z so the upper valley is not classified by Y.
        zs=np.unique(ts[:,:,2]);edge=[]
        for z in zs:
            p=repair.section_points(ts,z)
            edge.append(np.max(abs(p[:,0])+.41*p[:,1]))
        rows=defaultdict(list)
        for g in e['groups']:
            for t in np.array(g['corners']):
                w=abs(t[:,0])+.41*t[:,1]
                depth=np.interp(t[:,2],zs,edge)-w
                n=u.normal(t)
                bed=(np.max(depth)-np.min(depth)<2e-5 and np.mean(depth)>.22 and abs(n[0])>.90)
                rows[g['material'] if bed else DARK].append(t)
        e['groups']=u.groups(rows);CHANGES.append(e['name'])
        shell=next(e for e in objects if e['name']==side+' | Continuous shell and stepped recess entry')
        rows=defaultdict(list);returns=[]
        for g in shell['groups']:
            for t in np.array(g['corners']):
                n=u.normal(t)
                if n[1]<-.1 and n[2]>.2 and abs(n[0])<.85 and -7.33<t[:,2].mean()<-4.54:
                    returns.append(t)
                else:
                    rows[g['material']].append(t)
        # One continuous physical chart along the repaired diagonal, instead
        # of changing projection halfway through the thin return face.
        a=np.array(returns)
        if len(a):
            along=u.normalize(np.array([0,2.11,2.776]))
            n=u.normalize(sum(u.normal(t)*w for t,w in zip(a,u.native.area(a[:,:,:3]))))
            along=u.normalize(along-n*(along@n));across=np.cross(n,along)
            xy=np.stack([a[:,:,:3]@along,a[:,:,:3]@across],-1)
            uv.patch_grid(a,xy,DARK,[(.02,.865,.98,.98)],0,.17,rows,shell['name']+' | continuous dark diagonal return')
        shell['groups']=u.groups(rows);CHANGES.append(shell['name'])
        # Carry the same colour into the short descending branch at the Y
        # junction. Its physical leading edge is z+y=-0.10 after deformation.
        branch=next(e for e in objects if e['name']==side+' | Deep aft ventilation chamber')
        rows=defaultdict(list)
        for g in branch['groups']:
            for t in np.array(g['corners']):
                rows[DARK].extend(old.fan(old.clip(t,[0,1,1,-.35])))
                rows[g['material']].extend(old.fan(old.clip(t,[0,1,1,-.35],False)))
        branch['groups']=u.groups(rows);CHANGES.append(branch['name'])


def main_engine(objects):
    engine=next(e for e in objects if e['name'].startswith('Central engine'))
    rows=defaultdict(list)
    for g in engine['groups']:
        for t in np.array(g['corners']):
            rows[g['material']].extend(old.fan(old.clip(t,[0,0,-1,ENGINE_SEAM])))
    engine['groups']=u.groups(rows);engine['owner']='main_engine';CHANGES.append(engine['name'])
    # Cap the detached engine's intact mounting face. This is not a damage cap.
    p=repair.section_points(u.triangles(engine),ENGINE_SEAM)
    p=np.unique(p.round(7),axis=0);p=p[ConvexHull(p[:,:2]).vertices]
    b=u.B();old.face(b,p,[0,0,-1],DARK,.21)
    old.add(objects,'Main engine | closed mounting face',b,'main_engine')
    # Remove the old hull rear cap inside the engine, which looked like a
    # second engine base. A single recessed structural bulkhead replaces it.
    core=next(e for e in objects if e['name']=='Continuous forebody | deeper cabin belly and lower chine')
    rows=defaultdict(list);removed=[]
    for g in core['groups']:
        for t in np.array(g['corners']):
            if np.max(abs(t[:,2]-ENGINE_SEAM))<1e-5:
                removed.append(t)
            else:
                rows[g['material']].append(t)
    core['groups']=u.groups(rows);CHANGES.append(core['name'])
    q=np.unique(np.array(removed)[:,:,:3].reshape(-1,3).round(7),axis=0)
    q=q[ConvexHull(q[:,:2]).vertices];q[:,2]-=.025
    b=u.B();old.face(b,q,[0,0,1],DARK,.22)
    old.add(objects,'Hull | main engine receiving bulkhead',b)
    dump('engine_partition.json',dict(semantic='main_engine',seam_z=ENGINE_SEAM,
        removed_hidden_front_shell=True,removed_old_hull_backing_triangles=len(removed),
        side_engines_unchanged=True,damage_cap_authored=False,
        note='Standalone intact engine for CollisionGroup. Final wound/SUR/LODs remain pending.'))


def geometry():
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'))
    objects=data['objects']
    cargo(objects)
    dark_frames(objects)
    main_engine(objects)
    # Boards was only an old mesh partition. Its physical hull belongs to
    # Root; the substantial upper cargo hull remains a separate fixed batch.
    for e in objects:
        if e['owner']=='bw_boards_lod1':
            e['owner']='Root'
        if any(s in e['name'] for s in ('Continuous shell and stepped recess entry',
            'Upper bevel frame and recessed quadrilateral','Lower inset wall beneath the upper return',
            'Deep aft ventilation chamber','Louvers on the deep chamber backing')):
            e['owner']='bf28_crown_lod1'
        for g in e['groups']:
            t=np.array(g['corners'],float);p=t[:,:,:3].astype('<f4').astype(float)
            keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-8
            g['corners']=t[keep]
        e['groups']=[g for g in e['groups'] if len(g['corners'])]
    data['objects']=[e for e in objects if e['groups']]
    data['triangles']=sum(len(g['corners']) for e in data['objects'] for g in e['groups'])
    data['cmp02']=dict(changed_objects=CHANGES,source_sha256=u.digest(SOURCE/'geometry.json'),
        lift=[LIFT,LIFT,0],slide=SLIDE,rotation=0,main_engine='main_engine',boards_removed=True)
    dump('geometry.json',data)
    shutil.copyfile(SOURCE/'materials.json',OUT/'materials.json')
    return data


def rig(nodes):
    cmpnd=f.mesh.child(nodes[0],'Cmpnd')
    # Replace boards semantic with the independent engine. Private filenames
    # will receive a fresh export salt after all references are constructed.
    for c in cmpnd.children:
        if c.name=='Cons':
            continue
        n=f.mesh.child(c,'Object name')
        if n.blob.split(b'\0')[0]==b'bw_boards_lod1':
            n.blob=b'main_engine\0'
    names=f.component_map(nodes)
    fix=[];pris=[]
    for name in names.values():
        if name=='Root':
            continue
        if name.startswith('baydoor'):
            side=1 if name=='baydoor01_lod1' else -1
            parent='bf28_cargo_'+('port' if side<0 else 'star')+'_lift'
            pris.append(old.joint(parent,name,'Pris',axis=[side*SLIDE,0,0]))
        elif name.endswith('_lift'):
            side=-1 if 'port' in name else 1
            pris.append(old.joint('Root',name,'Pris',axis=[side*LIFT,LIFT,0]))
        elif 'wing2' in name:
            side=-1 if 'port' in name else 1
            pris.append(old.joint(name.replace('wing2','wing'),name,'Pris',[-side*old.TRAVEL,0,0],axis=[side*old.TRAVEL,0,0]))
        else:
            fix.append(old.joint('Root',name,'Fix'))
    f.mesh.child(cmpnd,'Cons').children=[f.mesh.Node('Fix',b''.join(fix)),f.mesh.Node('Pris',b''.join(pris))]
    scripts=f.mesh.child(f.mesh.child(nodes[0],'Animation'),'Script')
    cargo_script=f.mesh.child(scripts,'Sc_open baydoor')
    channels=[]
    for i,(side,name) in enumerate(((1,'baydoor01_lod1'),(-1,'baydoor02_lod1'))):
        parent='bf28_cargo_'+('port' if side<0 else 'star')+'_lift'
        channels.append(old.channel(parent,'Root',[(0,0),(.6,1),(3.333333,1)],i*2))
        channels.append(old.channel(name,parent,[(0,0),(.6,0),(3.333333,1)],i*2+1))
    cargo_script.children=channels


def hardpoints(nodes):
    assert u.digest(USER)==USER_SHA
    source=old.controls.extract(USER)
    hp=copy.deepcopy(source['hardpoints'])
    engine_hp=('HpEngine03','HpEngineGlow','HpRunningLight07','HpContrail03')
    for h in hp:
        h['method']='User CMP, byte-exact HP values; no automatic refitting'
        if h['owner']=='bw_boards_lod1':
            h['owner']='Root'
        if h['name'] in engine_hp:
            h['owner']='main_engine'
    # Unique receiving hardpoint, separate from the user's equipment mounts.
    values=dict(Position=[0,1.05,ENGINE_SEAM-.025],Orientation=np.eye(3).flatten().tolist())
    h=dict(name='DpMainEngine01',owner='Root',kind='Fixed',values=values,method='New central engine receiving seam')
    h['tree']=old.controls.encode(f.folder(h['name'],*[f.mesh.Node(k,np.array(v,'<f4').tobytes()) for k,v in values.items()]))
    hp.append(h)
    mapping={v:k for k,v in f.component_map(nodes).items()}
    for owner,file in mapping.items():
        part=f.mesh.child(nodes[0],file)
        part.children=[n for n in part.children if n.name.lower()!='hardpoints']
        kinds=[]
        for kind in ('Fixed','Revolute'):
            rows=[old.controls.decode(h['tree']) for h in hp if h['owner']==owner and h['kind']==kind]
            if rows:
                kinds.append(f.folder(kind,*rows))
        if kinds:
            part.children.append(f.folder('Hardpoints',*kinds))
    dump('hardpoint_proposal.json',hp)
    return hp


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    assert u.digest(USER)==USER_SHA
    assert u.digest(SOURCE/'bw_pir_freighter_review_open.cmp')==USER_SHA,'User changed HP again: reconcile before exporting'
    if (OUT/'manifest.json').exists():
        previous=json.loads((OUT/'manifest.json').read_text('utf8'))
        for e in previous['exports']:
            p=OUT/e['path'].split('/')[-1]
            assert u.digest(p)==e['sha256'],'Output CMP was edited: preserve it before regeneration'
    data=geometry()
    header,nodes=f.mesh.read_tree((SOURCE/'bw_pir_freighter_animated.cmp').read_bytes())
    rig(nodes)
    hp=hardpoints(nodes)
    world=defaultdict(list)
    for e in data['objects']:
        world[e['owner']].extend(e['groups'])
    world={n:f.merge(gs) for n,gs in world.items()}
    assert set(world)==set(f.component_map(nodes).values())
    native.codec.private_salt=native.salt_private
    exports=[]
    for filename,animated in [('bw_pir_freighter_review_open.cmp',False),('bw_pir_freighter_animated.cmp',True)]:
        exports.append(native.codec.export(header,nodes,world,('Sc_extend wing',0),OUT/filename,animated))
    # A separate static open-hold view makes the interior inspectable without
    # relying on a particular previewer's native animation implementation.
    static=copy.deepcopy(nodes);opened=copy.deepcopy(world)
    for owner,groups in opened.items():
        if owner.startswith('baydoor'):
            side=1 if owner=='baydoor01_lod1' else -1
            delta=[side*(LIFT+SLIDE),LIFT,0]
        elif owner.endswith('_lift'):
            side=-1 if 'port' in owner else 1
            delta=[side*LIFT,LIFT,0]
        else:
            continue
        for g in groups:
            g['corners'][:,:,:3]+=delta
    cons=f.mesh.child(f.mesh.child(static[0],'Cmpnd'),'Cons')
    cons.children=[f.mesh.Node('Fix',b''.join(old.joint('Root',n,'Fix')
                  for n in f.component_map(static).values() if n!='Root'))]
    static[0].children=[n for n in static[0].children if n.name.lower()!='animation']
    exports.append(native.codec.export(header,static,opened,('Sc_extend wing',0),OUT/'bw_pir_freighter_review_bay_open.cmp',False))
    dump('authoring_controls.json',old.controls.extract(OUT/'bw_pir_freighter_animated.cmp'))
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)}
    joints=native.reference.a.full.constructs(flat)
    channels=native.reference.a.full.channels(flat,joints)
    dump('rig.json',dict(joints=joints,channels=channels))
    dump('manifest.json',dict(stage='BF28 CMP/02: sliding cargo and independent main engine',
        source_geometry_sha256=u.digest(SOURCE/'geometry.json'),source_user_cmp_sha256=USER_SHA,
        geometry_sha256=u.digest(OUT/'geometry.json'),shared_mat=str(native.MAT),shared_mat_sha256=u.digest(native.MAT),
        exports=exports,hardpoints=len(hp),user_hp_preserved=56,installed=False,lods=1,sur=False,damage=False,wire=False))
    print('EXPORTED',data['triangles'],'triangles',len(hp),'HP',flush=True)


if __name__=='__main__':
    main()
