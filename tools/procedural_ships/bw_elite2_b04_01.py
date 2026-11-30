"""BW ELITE2: accepted elite with upper-wing-owned articulated side bars.

Offline prototype only. No game/Pythonlancer writes or material libraries.
"""
import copy
import json
import math
import shutil
import struct
import sys
from pathlib import Path
import numpy as np
import bw_elite_final as d

f=d.f
b=d.proto.b
ROOT=d.ROOT
TOPIC=ROOT/'out/ship_design/bw_family/vheavy_fighter'
OUT=TOPIC/'prototypes/b04_01'
REF=TOPIC/'references/elite2_b04_01'
NATIVE=d.GAME/'DATA/ships/border_world/bw_vheavy_fighter/bw_vheavy_fighter.cmp'
BASE=d.GAME/'Assets/Pythonlancer/assets/ships/border_world/bw_pir_elite/bw_pir_elite.cmp'
HP=d.OUT/'bw_pir_elite_review_open.cmp'
GEOMETRY=d.PREVIOUS/'geometry.json'
USER_IMAGE=Path('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-1pE3dN.png')
BAR_ANGLE=math.radians(38)
BAR_PIVOT=np.array([6.96,-.285,-.15])
BAR_CENTRES=np.array([BAR_PIVOT,[6.96,-1.82,-.15],[5.48,-4.96,-.50]])
ANIMATED='bw_pir_elite2_b04_animated.cmp'
REVIEW='bw_pir_elite2_b04_review_open.cmp'


def read(path):return json.loads(path.read_text(encoding='utf8'))


def audit():
    assert shutil.disk_usage(ROOT).free>2*1024**3
    REF.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    sources={}
    for key,path in [('native_vheavy.cmp',NATIVE),('accepted_elite.cmp',BASE),('elite_user_hp.cmp',HP),('user_concept.png',USER_IMAGE)]:
        target=REF/key
        if target.exists():assert f.digest(target)==f.digest(path),('Source changed',path)
        else:shutil.copyfile(path,target)
        sources[key]=dict(original=str(path),pinned=str(target),sha256=f.digest(target))
    sources['geometry']=dict(original=str(GEOMETRY),sha256=f.digest(GEOMETRY))
    reports={}
    for label,path in [('native',REF/'native_vheavy.cmp'),('elite',REF/'accepted_elite.cmp')]:
        _,ns=d.tree(path);flat={p.lower():n.blob for p,n in f.mesh.walk(ns)}
        joints=d.aa.constructs(flat);channels=d.aa.channels(flat,joints)
        if label=='native':
            import bw_family_audit as a
            scene,mats,_=a.a.source.load(dict(model=NATIVE.relative_to(d.GAME/'DATA').as_posix(),materials=['ships/border_world/bw_ships.mat','fx/envmapbasic.mat']),pose=('Sc_extend wing',0))
            names={k.lower():v for k,v in f.component_map(ns).items()};world={}
            for g in scene:world.setdefault(names[g['part'].lower()],[]).append(g)
        else:world=d.world(ns,('Sc_extend wing',0))
        parts={}
        for name,gs in world.items():
            p=d.points(gs);parts[name]=dict(bounds=[p.min(0),p.max(0)],triangles=sum(len(g['corners']) for g in gs))
        reports[label]=dict(source=sources['native_vheavy.cmp' if label=='native' else 'accepted_elite.cmp'],parts=parts,constructs=joints,channels=channels)
        print(label,[(n,np.round(v['bounds'],3).tolist()) for n,v in parts.items() if 'wing' in n],flush=True)
        print('joints',[(j['name'],j['parent'],j['kind'],j.get('axis')) for j in joints if 'wing' in j['name']],flush=True)
        if label=='native':
            import bw_family_audit as a
            scene=[dict(g,part=n) for n,gs in world.items() for g in gs]
            center,radius=a.frame(scene)
            rows=[]
            for direction,title in [((0,0,-1),'FRONT'),((1,0,0),'SIDE'),((1,.5,-1.4),'FRONT 3/4')]:
                rows.append([(title,a.a.source.render(scene,mats,center,radius,direction,650,'texture'))])
            a.sheet(REF/'native_regular.jpg',rows,1,'CURRENT MOD: ordinary bw_vheavy_fighter','Native source; not authenticated retail.',size=650)
            d.dump(REF/'native_world.json',world)
    d.dump(REF/'source_audit.json',reports);d.dump(REF/'sources.json',sources)
    data=read(GEOMETRY)
    for o in data['objects']:
        if 'wing' in o['owner'].lower():
            p=d.points(o['groups']);print(o['name'],o['owner'],np.round([p.min(0),p.max(0)],3).tolist(),flush=True)
            if o['name'].startswith('Starboard'):
                tip=p[p[:,0]>p[:,0].max()-.22]
                print('TIP',np.unique(tip.round(3),axis=0).tolist(),flush=True)


def bar(side):
    """One closed, mitred two-segment spar; longitudinal charts follow its bend."""
    centers=BAR_CENTRES.copy();deltas=np.diff(centers,axis=0)
    lengths=np.linalg.norm(deltas,axis=1);travel=np.r_[0,np.cumsum(lengths)]
    tangent=deltas[:,:2]/np.linalg.norm(deltas[:,:2],axis=1)[:,None]
    normals=np.c_[-tangent[:,1],tangent[:,0]]
    nmid=normals.sum(0);nmid/=np.linalg.norm(nmid);nmid/=nmid@normals[0]
    ns=[normals[0],nmid,normals[1]]
    widths=[.24,.24,.20];depths=[.76,.74,.56]
    rings=[];coords=[]
    for p,n,w,z,s in zip(centers,ns,widths,depths,travel):
        # Clockwise section viewed along its path. Face orientation is checked below.
        rings.append([p+np.array([n[0]*dx,n[1]*dx,dz]) for dx,dz in [(-w/2,-z/2),(w/2,-z/2),(w/2,z/2),(-w/2,z/2)]])
        coords.append([(s,dx,dz) for dx,dz in [(-w/2,-z/2),(w/2,-z/2),(w/2,z/2),(-w/2,z/2)]])
    faces=[]
    for k in range(2):
        for j in range(4):faces.append(([rings[k][j],rings[k][(j+1)%4],rings[k+1][(j+1)%4],rings[k+1][j]],
            [coords[k][j],coords[k][(j+1)%4],coords[k+1][(j+1)%4],coords[k+1][j]],j,(centers[k]+centers[k+1])/2))
    faces += [(rings[0],coords[0],4,centers[0]+deltas[0]*.05),(rings[-1],coords[-1],5,centers[-1]-deltas[-1]*.05)]
    groups={}
    for p,q,j,inside in faces:
        p=np.array(p);q=np.array(q);n=np.cross(p[1]-p[0],p[2]-p[0])
        if n@(p.mean(0)-inside)<0:p=p[::-1];q=q[::-1];n=-n
        n/=np.linalg.norm(n)
        if j in (0,2):
            mid=f.mesh.crc('pir_bw_panel_256');uv=np.c_[.025+q[:,0]*.173,.70+(q[:,1]+.12)*.173]
        elif j in (1,3):
            mid=f.mesh.crc('pir_bw_panel_256' if j==1 else 'pir_bw_panel_256D')
            uv=np.c_[.025+q[:,0]*.173,.855+(q[:,2]+.38)*.173]
        else:
            mid=f.mesh.crc('pir_bw_panel_128');uv=np.c_[.075+(q[:,1]+.12)*.20,.27+(q[:,2]+.38)*.20]
        a=np.c_[p,np.tile(n,(len(p),1)),uv]
        if side<0:a[:,0]*=-1;a[:,3]*=-1;a=a[::-1]
        for tri in ([0,1,2],[0,2,3]):groups.setdefault(mid,[]).append(a[tri])
    name='Port' if side<0 else 'Starboard';owner='bw_'+('port' if side<0 else 'star')+'_sidebar_lod1'
    return dict(name=name+'_Upper_attached_free_side_bar',owner=owner,category='ELITE2 side bars',
        groups=[dict(material=mid,corners=np.array(ts)) for mid,ts in groups.items()])


def rig(nodes):
    """Lower wings first. Upper slide and inward spar sweep follow, then reverse."""
    nodes=b.normalized_tree(nodes)
    compound=f.mesh.child(nodes[0],'Cmpnd');cons=f.mesh.child(compound,'Cons')
    records=d.records(cons);base_pose=d.runtime(nodes)
    next_index=max(struct.unpack('<I',f.mesh.child(e,'Index').blob)[0] for e in compound.children if e.name!='Cons')+1
    for side,label in [(-1,'port'),(1,'star')]:
        name='bw_'+label+'_sidebar_lod1';parent='bw_'+label+'_wingX01_lod1';file='elite2_'+label+'_sidebar.3db'
        compound.children.append(f.folder('Part_'+name,f.mesh.Node('Object name',name.encode()+b'\0'),f.mesh.Node('File name',file.encode()+b'\0'),f.mesh.Node('Index',struct.pack('<I',next_index))))
        next_index+=1;nodes[0].children.append(f.folder(file,f.folder('MultiLevel')))
        pr,pt=base_pose[parent.lower()];inv=np.linalg.inv(pr);pivot=BAR_PIVOT*np.array([side,1,1])
        values=np.r_[inv@(pivot-pt),[0,0,0],inv.ravel(),inv@np.array([0,0,-side]),0,BAR_ANGLE]
        records[name]=('Rev',d.s64(parent)+d.s64(name)+values.astype('<f4').tobytes())
    cons.children=[f.mesh.Node(kind,b''.join(raw for k,raw in records.values() if k==kind)) for kind in ('Fix','Pris','Rev')]
    scripts=f.mesh.child(f.mesh.child(nodes[0],'Animation'),'Script')
    # Keep both native cargo scripts exactly; replace wing/launch channels only.
    scripts.children=[s for s in scripts.children if s.name.lower() not in ('sc_extend wing','sc_launch extend')]
    phase={}
    for name,(kind,raw) in records.items():
        if 'sidebar' in name:keys=[[0,0],[1.5,0],[3,BAR_ANGLE]]
        elif 'wingX02' in name:keys=[[0,-math.pi/2],[1.5,0],[3,0]]
        elif 'wingX01' in name:keys=[[0,1],[1.5,1],[3,0]]
        else:continue
        phase[name]=keys
    for script,reverse in [('Sc_extend wing',False),('Sc_launch extend',True)]:
        maps=[]
        for name,keys in phase.items():
            values=([[0,keys[-1][1]]]+[[8-t,v] for t,v in reversed(keys)]) if reverse else keys
            parent=f.mesh.string(records[name][1][:64])
            maps.append(f.folder('Joint map '+str(len(maps)),f.mesh.Node('Parent name',parent.encode()+b'\0'),f.mesh.Node('Child name',name.encode()+b'\0'),
                f.folder('Channel',f.mesh.Node('Header',struct.pack('<IfI',len(values),-1,1)),f.mesh.Node('Frames',np.array(values,'<f4').tobytes()))))
        scripts.children.append(f.folder(script,*maps))
    return nodes,phase


def build():
    if not (REF/'sources.json').exists():audit()
    sources=read(REF/'sources.json')
    for v in sources.values():assert f.digest(Path(v.get('pinned',v['original'])))==v['sha256']
    if (OUT/'manifest.json').exists():
        old=read(OUT/'manifest.json')
        for key in ('export','animated_export'):
            p=Path(old[key]['path'])
            assert not p.exists() or f.digest(p)==old[key]['sha256'],'Preserve manual HP edits before rebuild'
    header,baseline=d.tree(REF/'accepted_elite.cmp');_,edited=d.tree(REF/'elite_user_hp.cmp')
    hp=d.hardpoints(edited);d.set_hardpoints(baseline,hp)
    world=d.world(baseline,('Sc_extend wing',0))
    data=read(GEOMETRY);old_objects=copy.deepcopy(data['objects'])
    additions=[bar(s) for s in (-1,1)]
    data['objects']+=additions
    for ob in additions:world[ob['owner']]=ob['groups']
    nodes,phase=rig(baseline)
    animated=b.export(header,nodes,world,('Sc_extend wing',0),OUT/ANIMATED,animated=True)
    static=b.export(header,nodes,world,('Sc_extend wing',0),OUT/REVIEW)
    _,ns=d.tree(OUT/ANIMATED);actual=d.world(ns,('Sc_extend wing',0));names=f.component_map(ns)
    original_error=0.
    for name,gs in d.world(baseline,('Sc_extend wing',0)).items():
        expected={g['material']:g['corners'] for g in f.merge(gs)}
        for g in f.merge(actual[name]):original_error=max(original_error,float(np.max(abs(g['corners']-expected[g['material']]))))
    assert original_error<2e-6,original_error
    assert data['objects'][:-2]==old_objects
    flat={p.lower():n.blob for p,n in f.mesh.walk(ns)};joints=d.aa.constructs(flat);channels=d.aa.channels(flat,joints)
    assert all(c['bound_joint'] and c['native_size_valid'] and c['finite'] and c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    launch=d.runtime(ns,8,'Sc_launch extend');flight=d.runtime(ns,0);launch_error=max(float(np.max(abs(launch[n][i]-flight[n][i]))) for n in flight for i in (0,1))
    assert launch_error<1e-6,launch_error
    h=d.hardpoints(ns,('Sc_extend wing',0));hp_error=0
    for name,point in hp.items():
        assert h[name]['owner']==point['owner']
        for key in ('position','orientation'):hp_error=max(hp_error,float(np.max(abs(h[name][key]-point[key]))))
    assert hp_error<2e-6 and len(h)==len(hp)==57
    # Persist actual exported local geometry and parent hierarchy for Blender.
    local=f.local_geometry(ns);parents={j['name']:j['parent'] for j in joints}
    data['rig_objects']=[dict(name=name,parent=parents.get(name),groups=local[file]) for file,name in names.items()]
    data['hardpoints']={k:{a:v for a,v in p.items() if a!='leaves'} for k,p in h.items()}
    data['frames']={str(frame):d.runtime(ns,(61-frame)/20 if frame<=61 else (frame-61)/20) for frame in range(1,122)}
    data['flight_transforms']=flight
    data['sources']={str(REF/k):v['sha256'] for k,v in sources.items() if k!='geometry'}
    data['source_cmp_sha256']=animated['sha256'];data['bar_centres']=BAR_CENTRES;data['bar_angle_degrees']=math.degrees(BAR_ANGLE)
    used={g['material'] for gs in actual.values() for g in gs};mats=f.audit.material_table([d.MAT,d.ENV])
    assert used<=set(mats)
    for ob in additions:
        for g in ob['groups']:assert 'metal' not in (mats[g['material']]['name']+mats[g['material']]['texture']).lower()
    d.dump(OUT/'geometry.json',data)
    d.dump(OUT/'manifest.json',dict(stage='offline LOD0 shape and articulation prototype',source_geometry=str(GEOMETRY),sources=sources,
        export=static,animated_export=animated,original_objects=len(old_objects),added_objects=[o['name'] for o in additions],
        triangles=sum(sum(len(g['corners']) for g in gs) for gs in actual.values()),
        original_geometry_uv_max_error=original_error,hardpoints_preserved=57,hardpoint_max_error=hp_error,
        wing_keys=phase,lower_up_degrees=90,bar_inward_degrees=math.degrees(BAR_ANGLE),upper_inward_travel=.85,
        lower_then_bar=True,bars_parented_to_upper_wings=True,lower_bar_attachment=False,launch_end_error=launch_error,
        external_materials=[str(d.MAT),str(d.ENV)],new_mat=False,new_decor=False,installed=False,game_launched=False))
    print('ELITE2 PROTOTYPE',sum(sum(len(g['corners']) for g in gs) for gs in actual.values()),'triangles; 57 HP; original geometry/UV error',original_error,flush=True)


if __name__=='__main__':
    audit() if '--audit' in sys.argv else build()
