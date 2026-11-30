"""ELITE2 review 02: shaped side assemblies and simultaneous folding."""
import copy,json,math,shutil,struct,sys
from pathlib import Path
import numpy as np
import bw_elite2_b04_01 as p

d,f,b=p.d,p.f,p.b
OUT=p.OUT.parent/'b04_02'
REF=p.TOPIC/'references/elite2_b04_02'
DURATION=2.0
ANIMATED=p.ANIMATED
REVIEW=p.REVIEW
read=p.read
BASE_RIG=p.rig
PALE=f.mesh.crc('pir_bw_panel_128')
PANEL=f.mesh.crc('pir_bw_panel_256')
DARK=f.mesh.crc('pir_bw_panel_256D')
BRONZE=f.mesh.crc('b04_review_bronze')
UPRIGHT_HOLE=np.array([[.24,.13],[.70,.13],[.78,.23],[.78,.82],[.68,.91],[.24,.91]])
# y, centre x, thickness, leading z, trailing z. The knee has a swept
# fore/aft flare, not a box attached beside a constant-width stick.
PROFILE=np.array([
    [-.285,6.96,.24,-.52,.23],
    [-.60,6.96,.36,-.68,.48],
    [-1.70,6.96,.36,-.68,.48],
    [-1.92,6.92,.54,-1.38,1.12],
    [-2.25,6.74,.54,-1.38,1.12],
    [-2.40,6.65,.40,-1.22,.40],
    [-2.65,6.52,.32,-1.09,-.17],
    [-4.70,5.57,.27,-2.03,-1.33],
    [-4.96,5.48,.21,-2.12,-1.47],
])


def reference_study():
    import bw_family_audit as a
    assert shutil.disk_usage(p.ROOT).free>2*1024**3
    REF.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    sources=p.read(p.REF/'sources.json');assert f.digest(p.NATIVE)==sources['native_vheavy.cmp']['sha256']
    scene,mats,_=a.a.source.load(dict(model=p.NATIVE.relative_to(d.GAME/'DATA').as_posix(),materials=['ships/border_world/bw_ships.mat','fx/envmapbasic.mat']),pose=('Sc_extend wing',0))
    _,ns=d.tree(p.NATIVE);names={k.lower():v for k,v in f.component_map(ns).items()}
    upper=[g for g in scene if names[g['part'].lower()]=='bw_star_wingX01_lod1']
    rows=[]
    for name,direction in [('front',(0,0,-1)),('outside',(1,0,0)),('front_oblique',(1,.25,-1)),('rear_oblique',(1,.2,1))]:
        image=a.a.source.render(upper,mats,np.array([6,-2.75,-.5]),3.2,direction,850,'texture')
        image.save(REF/(name+'.png'))
        rows.append([(name,image)])
    a.sheet(REF/'native_side_detail.jpg',rows,1,'Ordinary BW VHEAVY: actual upper wing / side structure','Original geometry, current mod. No edits.',size=850)
    d.dump(REF/'native_side.json',dict(source=sources['native_vheavy.cmp'],groups=upper))
    print('NATIVE SIDE CLOSEUPS',REF,flush=True)


def ring(row):
    y,x,w,front,back=row;bevel=min(.055,w*.18)
    return np.array([[x-w/2+bevel,y,front],[x+w/2-bevel,y,front],
        [x+w/2,y,front+bevel],[x+w/2,y,back-bevel],
        [x+w/2-bevel,y,back],[x-w/2+bevel,y,back],
        [x-w/2,y,back-bevel],[x-w/2,y,front+bevel]])


def assembly(side):
    """One closed chamfered shell with two wells and an integrated raised knee."""
    builder=b.B();rings=[ring(s) for s in PROFILE]
    centers=np.array([[s[1],s[0],(s[3]+s[4])/2] for s in PROFILE])
    # Each perimeter rail has its own developed length. The flare projects far
    # beyond the centreline: using centreline length would stretch its ramps.
    rail_travel=[];side_travel=[]
    for j in range(8):
        rail=np.array([(r[j]+r[(j+1)%8])/2 for r in rings])
        rail_travel.append(np.r_[0,np.cumsum(np.linalg.norm(np.diff(rail,axis=0),axis=1))])
        side_travel.append(np.r_[0,np.cumsum(np.linalg.norm(np.diff(rail[:,:2],axis=0),axis=1))])

    def face(q,mid,uv,normal):
        builder.face(q,mid,(0,0,1,1),normal=normal,uv=uv)

    for k,(a,c) in enumerate(zip(rings,rings[1:])):
        for j in range(8):
            q=np.array([a[j],a[(j+1)%8],c[(j+1)%8],c[j]])
            normal=np.cross(q[1]-q[0],q[3]-q[0]);normal/=np.linalg.norm(normal)
            if normal@(q.mean(0)-(centers[k]+centers[k+1])/2)<0:normal=-normal
            # Coordinates shared along the entire physical rail. Broad armor
            # sections use calm panel128; the narrow edge uses panel256 trim.
            across=np.array([0,np.linalg.norm(q[1]-q[0]),np.linalg.norm(q[2]-q[3]),0])
            travel=rail_travel[j]
            longitudinal=np.array([travel[k],travel[k],travel[k+1],travel[k+1]])
            if j in (2,6):
                mid=PALE
                # The shoulder grows in Z, so reset-at-leading-edge strips
                # shear its two triangles severely. Keep absolute Z across
                # each side plane and develop the X/Y bend independently.
                st=side_travel[j]
                uv=np.c_[.56+q[:,2]*.21,.10+np.array([st[k],st[k],st[k+1],st[k+1]])*.15]
            elif j in (0,4):
                mid=BRONZE if k in (2,3,4) else PANEL
                uv=np.c_[.02+longitudinal*.125,.70+across*.20]
            else:
                mid=PANEL
                uv=np.c_[.02+longitudinal*.125,.857+across*.20]

            # The lower rail has its own pale frame and one mechanical strip.
            # Both sides are real pockets, with dark plain walls, not louvers
            # stretching across the side walls.
            special=j in (2,6) and k in (1,3,6)
            if not special:
                face(q,mid,uv,normal);continue

            def mapped(st):
                s,t=np.asarray(st).T
                return ((1-t)*(1-s))[:,None]*q[0]+((1-t)*s)[:,None]*q[1]+(t*s)[:,None]*q[2]+(t*(1-s))[:,None]*q[3]
            def surface_uv(st):
                s,t=np.asarray(st).T
                return ((1-t)*(1-s))[:,None]*uv[0]+((1-t)*s)[:,None]*uv[1]+(t*s)[:,None]*uv[2]+(t*(1-s))[:,None]*uv[3]
            if k==1:
                hole=UPRIGHT_HOLE.copy()
                depth=.065;crop=(.834,.135,.968,.363)
            elif k==6:
                hole=np.array([[.18,.10],[.79,.10],[.84,.20],[.74,.86],[.56,.94],[.20,.88]])
                depth=.055;crop=(.681,.115,.758,.366)
            else:
                # The elbow's central armor block is part of the same shell.
                hole=np.array([[.30,.10],[.65,.10],[.72,.27],[.72,.76],[.64,.91],[.30,.91]])
                depth=-.09;crop=(.27,.45,.42,.515)
            pts,tris,loops=b.planar_mesh([[0,0],[1,0],[1,1],[0,1]],[hole])
            for ids in tris:face(mapped(pts[ids]),mid,surface_uv(pts[ids]),normal)
            contour=loops[1];mouth=mapped(contour)
            # A small chamfer leads into the mechanical field / raised block.
            inset=(contour-contour.mean(0))*.91+contour.mean(0)
            lip=mapped(inset)-normal*np.sign(depth)*.021
            bed=mapped(inset)-normal*depth
            for outer,inner,wall_mid in ((mouth,lip,PANEL),(lip,bed,BRONZE)):
                arc=np.r_[0,np.cumsum(np.linalg.norm(np.roll(outer,-1,axis=0)-outer,axis=1))]
                for i in range(len(outer)):
                    n=(i+1)%len(outer);quad=np.array([outer[i],outer[n],inner[n],inner[i]])
                    # Recess walls face the centre; raised armor sides face out.
                    nh=(quad.mean(0)-mouth.mean(0))*(-1 if depth>0 else 1)
                    suv=np.array([[arc[i],0],[arc[i+1],0],[arc[i+1],abs(depth)],[arc[i],abs(depth)]])*.22+[.02,.87]
                    face(quad,wall_mid,suv,nh)
            st=(inset-inset.min(0))/np.ptp(inset,axis=0)
            floor_uv=np.array(crop[:2])+st*np.array([crop[2]-crop[0],crop[3]-crop[1]])
            face(bed,DARK if depth>0 else PANEL,floor_uv,normal)
    for i,normal in ((0,[0,1,0]),(-1,[0,-1,0])):
        q=rings[i];uv=(q[:,[0,2]]-q[:,[0,2]].min(0))*.20+[.18,.45]
        face(q,PALE,uv,normal)
    groups,_=b.fix_tjunctions(builder.groups())
    groups=b.mirror(groups,side)
    label='Port' if side<0 else 'Starboard'
    return dict(name=label+'_Shaped_side_assembly',owner='bw_'+('port' if side<0 else 'star')+'_sidebar_lod1',
        category='ELITE2 sculpted side assemblies',groups=groups)


def rig(nodes):
    nodes,old_phase=BASE_RIG(nodes)
    compound=f.mesh.child(nodes[0],'Cmpnd');records=d.records(f.mesh.child(compound,'Cons'))
    scripts=f.mesh.child(f.mesh.child(nodes[0],'Animation'),'Script')
    scripts.children=[s for s in scripts.children if s.name.lower() not in ('sc_extend wing','sc_launch extend')]
    phase={name:[[0,keys[0][1]],[DURATION,keys[-1][1]]] for name,keys in old_phase.items()}
    for script,reverse in [('Sc_extend wing',False),('Sc_launch extend',True)]:
        maps=[]
        for name,keys in phase.items():
            values=([[0,keys[-1][1]],[5,keys[-1][1]],[5+DURATION,keys[0][1]]]) if reverse else keys
            parent=f.mesh.string(records[name][1][:64])
            maps.append(f.folder('Joint map '+str(len(maps)),f.mesh.Node('Parent name',parent.encode()+b'\0'),f.mesh.Node('Child name',name.encode()+b'\0'),
                f.folder('Channel',f.mesh.Node('Header',struct.pack('<IfI',len(values),-1,1)),f.mesh.Node('Frames',np.array(values,'<f4').tobytes()))))
        scripts.children.append(f.folder(script,*maps))
    return nodes,phase


def build():
    OUT.mkdir(parents=True,exist_ok=True)
    if not (REF/'native_side.json').exists():reference_study()
    # The prior exported review is protected against unincorporated hand edits.
    previous=p.OUT
    if (previous/'manifest.json').exists():
        prior=read(previous/'manifest.json')
        for key in ('export','animated_export'):
            assert f.digest(Path(prior[key]['path']))==prior[key]['sha256'],'Previous review has manual edits: preserve them before proceeding'
    # Reuse the accepted-elite exporter and exact original UV / 57 HP checks.
    p.OUT=OUT;p.bar=assembly;p.rig=rig
    p.build()
    _,nodes=d.tree(OUT/ANIMATED)
    data=read(OUT/'geometry.json')
    data['frames']={str(frame):d.runtime(nodes,abs(frame-61)/30) for frame in range(1,122)}
    data['side_profile']=PROFILE;data.pop('bar_centres',None)
    data['fold_duration']=DURATION;data['frames_per_second']=30
    data['sources'][str(REF/'native_side.json')]=f.digest(REF/'native_side.json')
    d.dump(OUT/'geometry.json',data)
    m=read(OUT/'manifest.json')
    m.update(revision='B04/02',lower_then_bar=False,simultaneous_start=True,fold_duration_seconds=DURATION,
        launch_flight_time=5+DURATION,new_decor=True,side_profile=PROFILE,
        native_side_reference=str(REF/'native_side.json'),
        design='Broad upper block, swept stepped elbow, raised integrated armor, tapering lower blade; real dark mechanical wells on both sides')
    # Check actual exported scalar channels, not just the authoring schedule.
    flat={path.lower():n.blob for path,n in f.mesh.walk(nodes)}
    joints=d.aa.constructs(flat);channels=d.aa.channels(flat,joints)
    for name,keys in m['wing_keys'].items():
        assert keys[0][0]==0 and keys[-1][0]==DURATION and keys[0][1]!=keys[-1][1]
    flight=d.runtime(nodes,0);first=d.runtime(nodes,DURATION/60)
    assert all(any(np.max(abs(first[n.lower()][i]-flight[n.lower()][i]))>1e-6 for i in (0,1)) for n in m['wing_keys'])
    m['all_six_owners_move_at_first_sample']=True
    d.dump(OUT/'manifest.json',m)
    print('B04/02: shaped side assemblies; all six moving owners start together',flush=True)


if __name__=='__main__':
    reference_study() if '--reference' in sys.argv else build()
