"""ELITE2: enlarge the ribbed lower wing into a full chord butt joint at the bar.

Offline visual prototype. Starts from the reviewed B04/03, including its HPs.
"""
import copy,json,math,shutil,struct,sys
from pathlib import Path
import numpy as np
import bw_elite2_b04_03 as prev

d,f,b=prev.d,prev.f,prev.b
ROOT=prev.ROOT
OUT=prev.OUT.parent/'b04_04'
REF=prev.REF.parent/'elite2_b04_04'
ANIMATED=prev.ANIMATED
REVIEW=prev.REVIEW
read=prev.read
PALE,PANEL,DARK,BRONZE=prev.PALE,prev.PANEL,prev.DARK,prev.BRONZE
PIPES=(.041,.392,.216,.669)
VENT=(.826,.124,.981,.365)
HONEY=(.040,.125,.216,.367)
BELT=(.022,.692,.985,.824)
PROFILE=np.array([
    [-.285,6.96,.32,-1.42,.67],
    [-.61,6.96,.42,-1.34,.60],
    [-1.70,6.96,.42,-1.31,.60],
    [-1.94,6.90,.58,-2.10,1.33],
    [-2.26,6.73,.58,-2.12,1.33],
    [-2.44,6.62,.42,-1.48,.30],
    [-2.68,6.49,.34,-1.70,-.85],
    [-4.76,5.73,.30,-2.50,-1.86],
    [-4.95,5.64,.34,-2.52,-1.17],
    [-5.40,5.64,.34,-2.48,-1.17],
    [-5.50,5.64,.32,-2.43,-1.17],
])
BAR_ANGLE=math.radians(30)
# The outboard edge has a full 1.17-long chord against the side beam.
# Broad leading expansion + stepped trailing teeth preserve the ribbed design.
OUTLINE=np.array([[1.47,-3.20],[2.12,-3.27],[4.65,-2.62],
    [5.43,-2.40],[5.43,-1.23],[5.10,-1.04],[4.83,-1.04],
    [4.83,-.70],[4.48,-.44],[4.10,-.44],[3.89,.13],[3.55,.13],
    [2.92,.94],[2.45,1.33],[1.47,1.53]])
POCKETS=[
    np.array([[1.96,-1.60],[2.70,-1.34],[2.88,-.79],[2.59,.65],[2.02,1.06],[1.88,.70]]),
    np.array([[2.18,-2.36],[4.88,-1.45],[4.63,-1.27],[3.30,-1.73],[2.06,-1.96]]),
    np.array([[3.90,-1.02],[4.61,-1.12],[4.17,-.58],[3.90,-.37]]),
    np.array([[3.02,-.06],[3.72,-.18],[3.48,.02],[3.02,.61],[2.84,.70]]),
    np.array([[1.94,-2.96],[2.13,-3.00],[3.22,-2.70],[3.55,-2.22],[3.29,-2.18],[2.12,-2.62]]),
    np.array([[3.65,-2.60],[5.18,-2.20],[5.18,-1.42],[5.02,-1.37],[4.85,-1.79],[4.05,-2.04]])
]


def recalc(groups):
    for g in groups:
        a=np.asarray(g['corners'],float)
        n=np.cross(a[:,1,:3]-a[:,0,:3],a[:,2,:3]-a[:,0,:3])
        n/=np.linalg.norm(n,axis=1)[:,None]
        a[:,:,3:6]=n[:,None,:];g['corners']=a


def wing_top(q):return np.c_[q[:,0],-4.99-.040*(q[:,0]-1.47),q[:,1]]
def wing_bottom(q):return np.c_[q[:,0],-5.29-.025*(q[:,0]-1.47),q[:,1]]


def exact_chart(points,crop,axes=(0,2),rotate=False):
    """Isotropic native atlas crop, centred on the physical plane footprint."""
    a=np.asarray(points)[:,list(axes)]
    if rotate:a=a[:,::-1]
    lo=a.min(0);span=np.maximum(np.ptp(a,axis=0),1e-9)
    size=np.array(crop[2:])-crop[:2];scale=min(size/span)
    return (np.array(crop[:2])+np.array(crop[2:]))/2+(a-lo-span/2)*scale


def emit(m,points,mid,uv,normal):m.face(points,mid,(0,0,1,1),normal=normal,uv=uv)


def edge_strip(m,a,c,mid=BRONZE,reverse=False):
    a=np.asarray(a);c=np.asarray(c)
    # Use the whole planar contour orientation, including its concave steps.
    axis=np.sum(np.cross(a,np.roll(a,-1,axis=0)),axis=0)
    flip=(np.dot(axis,c.mean(0)-a.mean(0))<0)!=reverse
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.roll(a,-1,axis=0)-a,axis=1))]
    for i in range(len(a)):
        j=(i+1)%len(a);q=np.array([a[i],a[j],c[j],c[i]])
        depth=[0,0,np.linalg.norm(c[j]-a[j]),np.linalg.norm(c[i]-a[i])]
        uv=np.c_[.025+np.array([arc[i],arc[i+1],arc[i+1],arc[i]])*.12,.86+np.array(depth)*.12]
        if flip:q=q[::-1];uv=uv[::-1]
        emit(m,q,mid,uv,None)


def wing():
    """Complete bilateral skin with six deep fields and angular raised spars."""
    m=b.B()
    # The wing's pointed silhouette is retained by explicit corner offsets;
    # no smoothing/subdivision that rounds its edges.
    inner=OUTLINE.mean(0)+(OUTLINE-OUTLINE.mean(0))*.971
    skins=[]
    for mapping,normal,direction in [(wing_top,np.array([.040,1,0]),1),(wing_bottom,np.array([-.025,-1,0]),-1)]:
        normal=normal/np.linalg.norm(normal)
        pts,tris,loops=b.planar_mesh(inner,POCKETS)
        world=mapping(pts)
        # One calm, physically scaled panel128 sheet per face; the different
        # recessed material makes the authored oblique spars readable.
        uv=np.c_[.07+(pts[:,0]-1.47)*.19,.06+(pts[:,1]+2.65)*.19]
        for ids in tris:emit(m,world[ids],PALE,uv[ids],normal)
        for i,loop in enumerate(loops[1:]):
            mouth=mapping(loop)
            tight=loop.mean(0)+(loop-loop.mean(0))*.945
            lip=mapping(tight)-normal*.027
            bed=mapping(tight)-normal*(.105 if i in (0,4,5) else .090)
            edge_strip(m,mouth,lip,PANEL,True)
            edge_strip(m,lip,bed,BRONZE,True)
            crop=(PIPES,BELT,HONEY,VENT,VENT,HONEY)[i]
            if i==1:
                # The long inset follows the oblique spar in physical space.
                along=np.array([1.,.337]);along/=np.linalg.norm(along)
                across=np.array([-along[1],along[0]])
                coords=np.c_[tight@along,tight@across]
                uvbed=exact_chart(np.c_[coords[:,0],np.zeros(len(coords)),coords[:,1]],crop)
            else:uvbed=exact_chart(bed,crop,rotate=i in (3,4))
            emit(m,bed,DARK,uvbed,normal)
        # A complete lip, not separate boxes added around a flat slab.
        outer=mapping(OUTLINE)-normal*.045
        outer_inner=mapping(inner)
        # The constrained triangulation may have refined the inner perimeter.
        # Fix T junctions after forming this bevel ring.
        edge_strip(m,outer,outer_inner,PANEL,False)
        skins.append(outer)
    edge_strip(m,skins[0],skins[1],BRONZE)
    groups,_=b.fix_tjunctions(m.groups())
    for g in groups:
        a=np.asarray(g['corners'],float);a[:,:,:3]=a[:,:,:3].round(6)
        area=np.linalg.norm(np.cross(a[:,1,:3]-a[:,0,:3],a[:,2,:3]-a[:,0,:3]),axis=1)
        g['corners']=a[area>1e-10]
    recalc(groups)
    return groups


def new_side(side):
    saved_profile=prev.PROFILE
    try:
        prev.PROFILE=PROFILE
        ob=prev.new_side(side)
    finally:prev.PROFILE=saved_profile
    ob['name']=('Port' if side<0 else 'Starboard')+'_Full_lower_chord_side_arch'
    return ob


def lower_land(side):
    """A thin forward fairing grown from the pod into the enlarged wing root."""
    shape=np.array([[.40,-3.61],[.74,-3.41],[1.72,-3.19],[1.83,-2.94],
        [1.83,.72],[1.60,.98],[1.04,.90],[1.04,-1.92],[.60,-2.76]])
    inner=shape.mean(0)+(shape-shape.mean(0))*.94
    top=lambda a:np.c_[a[:,0],-5.02-.055*(a[:,0]-.6),a[:,1]]
    bottom=lambda a:np.c_[a[:,0],-5.43-.01*(a[:,0]-.6),a[:,1]]
    m=b.B();skins=[]
    for mapping,normal in [(top,np.array([.055,1,0])),(bottom,np.array([-.01,-1,0]))]:
        normal=normal/np.linalg.norm(normal)
        pts,tris,_=b.planar_mesh(inner,[]);q=mapping(pts)
        uv=np.c_[.12+pts[:,0]*.21,.04+(pts[:,1]+3.61)*.21]
        for ids in tris:emit(m,q[ids],PALE,uv[ids],normal)
        outer=mapping(shape)-normal*.045
        edge_strip(m,outer,mapping(inner),PANEL,False);skins.append(outer)
    edge_strip(m,skins[0],skins[1],BRONZE)
    groups,_=b.fix_tjunctions(m.groups())
    for g in groups:
        a=np.asarray(g['corners'],float);a[:,:,:3]=a[:,:,:3].round(6)
        area=np.linalg.norm(np.cross(a[:,1,:3]-a[:,0,:3],a[:,2,:3]-a[:,0,:3]),axis=1)
        g['corners']=a[area>1e-10]
    recalc(groups)
    return dict(name=('Port' if side<0 else 'Starboard')+'_Lower_local_wing_land',owner='Root',
        category='Forward faired lower wing mount',groups=b.mirror(groups,side))


def archive_inputs():
    assert shutil.disk_usage(ROOT).free>2*1024**3
    OUT.mkdir(parents=True,exist_ok=True);REF.mkdir(parents=True,exist_ok=True)
    refs={}
    for name,path in [('wide_lower_join.png',Path('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-4tjhTg.png')),
                      ('review_open.cmp',prev.OUT/REVIEW),('animated.cmp',prev.OUT/ANIMATED)]:
        target=REF/name
        if target.exists():assert f.digest(target)==f.digest(path),('Source changed',path)
        else:shutil.copyfile(path,target)
        refs[name]=dict(original=str(path),pinned=str(target),sha256=f.digest(target))
    d.dump(REF/'sources.json',refs)
    return refs


def animate(nodes):
    """All six joints start together; side motion eases through the wing sweep."""
    cons=f.mesh.child(f.mesh.child(nodes[0],'Cmpnd'),'Cons')
    records=d.records(cons)
    for name,(kind,raw) in list(records.items()):
        if 'sidebar' in name:
            values=np.frombuffer(raw[128:],dtype='<f4').copy();values[-1]=BAR_ANGLE
            records[name]=(kind,raw[:128]+values.tobytes())
    cons.children=[f.mesh.Node(kind,b''.join(raw for k,raw in records.values() if k==kind)) for kind in ('Fix','Pris','Rev')]
    scripts=f.mesh.child(f.mesh.child(nodes[0],'Animation'),'Script')
    scripts.children=[s for s in scripts.children if s.name.lower() not in ('sc_extend wing','sc_launch extend')]
    phase={}
    for name,(kind,raw) in records.items():
        if 'sidebar' in name:
            phase[name]=[[2*u,BAR_ANGLE*(.04*u+.96*u**1.8)] for u in np.linspace(0,1,41)]
        elif 'wingX02' in name:phase[name]=[[2*u,-math.pi/2*(1-(.35*u+.65*u**.75))] for u in np.linspace(0,1,41)]
        elif 'wingX01' in name:phase[name]=[[2*u,1-(.3*u+.7*u**1.5)] for u in np.linspace(0,1,41)]
    for script,reverse in [('Sc_extend wing',False),('Sc_launch extend',True)]:
        maps=[]
        for name,keys in phase.items():
            values=([[0,keys[-1][1]]]+[[7-t,v] for t,v in reversed(keys)]) if reverse else keys
            parent=f.mesh.string(records[name][1][:64])
            maps.append(f.folder('Joint map '+str(len(maps)),f.mesh.Node('Parent name',parent.encode()+b'\0'),f.mesh.Node('Child name',name.encode()+b'\0'),
                f.folder('Channel',f.mesh.Node('Header',struct.pack('<IfI',len(values),-1,1)),f.mesh.Node('Frames',np.array(values,'<f4').tobytes()))))
        scripts.children.append(f.folder(script,*maps))
    return phase


def build():
    refs=archive_inputs()
    if (OUT/'manifest.json').exists():
        old=read(OUT/'manifest.json')
        for key in ('export','animated_export'):
            assert f.digest(Path(old[key]['path']))==old[key]['sha256'],'Preserve user edits before rebuilding'
    header,nodes=d.tree(REF/'animated.cmp');_,edited=d.tree(REF/'review_open.cmp')
    hp=d.hardpoints(edited);d.set_hardpoints(nodes,hp)
    phase=animate(nodes)
    data=read(prev.OUT/'geometry.json');before=copy.deepcopy(data['objects'])
    changed=[];lower=wing()
    new=[]
    for ob in before:
        if 'sidebar' in ob['owner']:
            new.append(new_side(-1 if 'port' in ob['owner'] else 1));changed.append(ob['name'])
        elif 'Lower_delta_to_side_arch' in ob['name']:
            side=-1 if ob['name'].startswith('Port') else 1
            new.append(dict(name=('Port' if side<0 else 'Starboard')+'_Lower_wide_ribbed_wing',owner=ob['owner'],
                category='ELITE2 new lower wing',groups=b.mirror(lower,side)))
            changed.append(ob['name'])
        elif 'Lower_local_wing_land' in ob['name']:
            new.append(lower_land(-1 if ob['name'].startswith('Port') else 1));changed.append(ob['name'])
        else:new.append(copy.deepcopy(ob))
    data['objects']=new
    world={}
    for ob in new:
        for group in ob['groups']:group['corners']=np.asarray(group['corners'],float)
        world.setdefault(ob['owner'],[]).extend(ob['groups'])
    animated=b.export(header,nodes,world,('Sc_extend wing',0),OUT/ANIMATED,animated=True)
    static=b.export(header,nodes,world,('Sc_extend wing',0),OUT/REVIEW)
    _,ns=d.tree(OUT/ANIMATED);flight=d.runtime(ns,0)
    h=d.hardpoints(ns,('Sc_extend wing',0));hp_error=0.
    assert len(h)==len(hp)==57
    for name,point in hp.items():
        assert h[name]['owner']==point['owner']
        for key in ('position','orientation'):hp_error=max(hp_error,float(np.max(abs(h[name][key]-point[key]))))
    assert hp_error<2e-6
    # The native flat arrays used by Blender must reflect the actual export.
    flat={path.lower():n.blob for path,n in f.mesh.walk(ns)}
    joints=d.aa.constructs(flat);channels=d.aa.channels(flat,joints)
    assert all(c['bound_joint'] and c['native_size_valid'] and c['finite'] and c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    names=f.component_map(ns);local=f.local_geometry(ns);parents={j['name']:j['parent'] for j in joints}
    data['rig_objects']=[dict(name=name,parent=parents.get(name),groups=local[file]) for file,name in names.items()]
    data['hardpoints']={k:{a:v for a,v in point.items() if a!='leaves'} for k,point in h.items()}
    data['flight_transforms']=flight
    data['frames']={str(frame):d.runtime(ns,abs(frame-61)/30) for frame in range(1,122)}
    data['source_cmp_sha256']=animated['sha256']
    data['sources']={str(Path(e['pinned'])):e['sha256'] for e in refs.values()}
    data['side_profile']=PROFILE;data['lower_outline']=OUTLINE;data['lower_pockets']=POCKETS
    data['bar_angle_degrees']=math.degrees(BAR_ANGLE)
    data['changed_objects']=changed
    used={g['material'] for ob in new for g in ob['groups']};mats=f.audit.material_table([d.MAT,d.ENV])
    assert used<=set(mats)
    for ob in new:
        if ob['name'] not in {o['name'] for o in before}:
            for g in ob['groups']:assert 'metal' not in (mats[g['material']]['name']+mats[g['material']]['texture']).lower()
    d.dump(OUT/'geometry.json',data)
    area=lambda a:abs(np.sum(a[:,0]*np.roll(a[:,1],-1)-a[:,1]*np.roll(a[:,0],-1)))/2
    manifest=dict(revision='B04/04',stage='offline LOD0 visual prototype',sources=refs,
        export=static,animated_export=animated,triangles=sum(len(g['corners']) for ob in new for g in ob['groups']),
        original_objects_preserved=len(before)-len(changed),changed_objects=changed,
        hardpoints_preserved=57,hardpoint_max_error=hp_error,simultaneous_start=True,
        fold_duration_seconds=2,upper_inward_travel=.85,bar_inward_degrees=math.degrees(BAR_ANGLE),lower_up_degrees=90,wing_keys=phase,
        full_chord_upper_root=[-1.42,.67],lower_outline=OUTLINE,side_profile=PROFILE,
        lower_plan_area_before=area(prev.OUTLINE),lower_plan_area_after=area(OUTLINE),
        lower_contact_edge_length=1.17,pockets_per_wing_side=6,
        external_materials=[str(d.MAT),str(d.ENV)],shared_mat_sha256=f.digest(d.MAT),
        new_mat=False,installed=False,game_launched=False)
    d.dump(OUT/'manifest.json',manifest)
    print('B04/04:',manifest['triangles'],'triangles; lower plan area growth',area(OUTLINE)/area(prev.OUTLINE),flush=True)


def check_export():
    m=read(OUT/'manifest.json');data=read(OUT/'geometry.json');old=read(prev.OUT/'geometry.json')
    new_by_name={o['name']:o for o in data['objects']}
    unchanged=[o for o in old['objects'] if o['name'] not in data['changed_objects']]
    assert len(unchanged)==34 and all(new_by_name[o['name']]==o for o in unchanged)
    for key in ('export','animated_export'):
        assert f.digest(Path(m[key]['path']))==m[key]['sha256']
    _,ns=d.tree(OUT/ANIMATED);actual=d.world(ns,('Sc_extend wing',0));expected={}
    for ob in data['objects']:
        for g in ob['groups']:g['corners']=np.array(g['corners'])
        expected.setdefault(ob['owner'],[]).extend(ob['groups'])
    error=0.
    for name,gs in actual.items():
        want={g['material']:g['corners'] for g in f.merge(expected[name])}
        for g in f.merge(gs):
            assert g['corners'].shape==want[g['material']].shape
            error=max(error,float(np.max(abs(g['corners']-want[g['material']]))))
    assert error<2e-6,error
    flight=d.runtime(ns,0);first=d.runtime(ns,1/30);launch=d.runtime(ns,7,'Sc_launch extend')
    all_move=all(any(np.max(abs(first[n.lower()][i]-flight[n.lower()][i]))>1e-6 for i in (0,1)) for n in m['wing_keys'])
    assert all_move
    launch_error=max(float(np.max(abs(launch[n][i]-flight[n][i]))) for n in flight for i in (0,1))
    assert launch_error<1e-6,launch_error
    _,original=d.tree(REF/'animated.cmp')
    def cargo(nodes):return {path.lower():node.blob for path,node in f.mesh.walk(nodes) if '/animation/' in path.lower() and 'baydoor' in path.lower()}
    assert cargo(original)==cargo(ns)
    assert f.digest(d.MAT)==m['shared_mat_sha256']
    report=dict(cmp_sha256=m['animated_export']['sha256'],unchanged_objects_exactly_preserved=len(unchanged),
        whole_export_max_geometry_normal_uv_error=error,all_six_joints_move_at_first_sample=all_move,
        reverse_launch_end_matches_flight_error=launch_error,cargo_channels_preserved=True,
        shared_mat_unchanged=True,manual_review_hardpoints_preserved=m['hardpoints_preserved'])
    d.dump(OUT/'export_validation.json',report)
    print('EXPORT CHECK:',report,flush=True)


if __name__=='__main__':
    check_export() if '--check' in sys.argv else build()
