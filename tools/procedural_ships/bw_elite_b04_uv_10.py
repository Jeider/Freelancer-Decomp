"""UV/10: low arch blends, pointed lower body, stepped wings and inset stern."""
import copy,json,math,shutil,struct
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_09 as prev
import bw_elite_b04_uv_05 as oldrig
import uv_mesh_seams
from bw_elite_b04_uv_01 import clip
b=prev.b;f=prev.f;P=prev.P;D=prev.D;W=prev.W;A=prev.A;WP=prev.WP
OUT=prev.OUT.parent/'b04_uv_10'
UPPER_TRAVEL=.85
LOWER_ANGLE=90
LOWER_PIVOT=(1.58,-5.05,-.4955)
intersections=prev.intersections


def metric(obj):
    """Common native atlas scale per face direction; retain material contrast."""
    groups=defaultdict(list)
    for g in obj['groups']:
        for t in np.array(g['corners']):
            n=prev.prev.prev.recalc(t);axis=np.argmax(abs(n));x,y,z=t[:,:3].T;mid=g['material']
            if mid==WP:groups[mid].append(t);continue
            ax=x if 'gondola' in obj['name'] else abs(x)
            q=np.c_[z,ax] if axis==1 else (np.c_[z,y] if axis==0 else np.c_[ax,y])
            if 'gondola' in obj['name']:q=q+[3.3,5.1] if axis==0 else (q+[0,5.1] if axis==2 else q+[3.3,0])
            elif axis==0:q=q+[3.2,.5]
            elif axis==1:q=q+[3.2,-1.0]
            else:q=q+[-1.0,.5]
            if mid==W:uv=np.array([.55,.72])+q*.10
            elif mid==D:uv=np.array([.05,.22])+q*.14
            else:mid=A;uv=np.array([.045,.22])+q*.125
            t[:,6:8]=uv;groups[mid].append(t)
    obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]


def arch_blends():
    stations=[(-3.15,1.02,1.76,.06,.12),(-2.94,1.02,1.80,.12,.28),
              (-1.45,.93,1.82,.18,.35),(.20,.98,1.84,.22,.35),(1.45,1.20,1.84,.20,.35)]
    rings=[np.array([[i,yi,z],[o,yo,z],[o+.02,-.25,z],[o-.08,-.51,z],[i+.08,-.51,z]]) for z,i,o,yi,yo in stations]
    m=b.B();b.loft(m,rings,P)
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        b.add(label+'_Lower_arch_to_core_blend',b.mirror(m.groups(),side))
        metric(b.OBJECTS[-1])


def lower_wings(data):
    for label,side in [('Port',-1),('Starboard',1)]:
        source=next(o for o in data['objects'] if o['name'].startswith(label+'_wide_wing'))
        obj=copy.deepcopy(source);obj['name']=label+'_Lower_stepped_B04_blade';obj['owner']='bw_'+('port' if side<0 else 'star')+'_wingX02_lod1'
        obj['category']='Lower wings / upper B04 contour'
        for g in obj['groups']:
            a=np.array(g['corners']);a[:,:,0]=side*(1.55+(abs(a[:,:,0])-2.66)*.80)
            a[:,:,1]=-5.00+a[:,:,1]*.75;a[:,:,2]=-.4955+(a[:,:,2]-.475)*.61
            for t in a:prev.prev.prev.recalc(t)
            g['corners']=a
        data['objects'].append(obj)


def lower_body(data):
    old=json.loads((prev.prev.OUT/'geometry.json').read_text(encoding='utf8'))
    obj=copy.deepcopy(next(o for o in old['objects'] if o['name'].startswith('Compact_lower_gondola')))
    # Small local flattening; unchanged aft cross-section still joins the nozzle.
    for g in obj['groups']:
        a=np.array(g['corners']);k=np.clip((.3245-a[:,:,2])/2.4,0,1)
        a[:,:,1]=-5.10+(a[:,:,1]+5.10)*(1-.12*k)
        for t in a:prev.prev.prev.recalc(t)
        g['corners']=a
    xyz=np.concatenate([g['corners'].reshape(-1,8)[:,:3] for g in obj['groups']]);zmin=xyz[:,2].min()
    keep=[];edges=defaultdict(list)
    for g in obj['groups']:
        a=g['corners'];a=a[~np.all(np.isclose(a[:,:,2],zmin),axis=1)]
        if len(a):keep.append(dict(material=g['material'],corners=a))
        for t in a:
            ps=[tuple(v[:3]) for v in t]
            for p,q in zip(ps,ps[1:]+ps[:1]):edges[tuple(sorted((p,q)))].append((p,q))
    back=np.unique(np.array([p for v in edges.values() if len(v)==1 for p in v[0]]),axis=0)
    assert np.allclose(back[:,2],zmin)
    center=(back[:,:2].min(0)+back[:,:2].max(0))*.5
    back=back[np.argsort(np.arctan2(back[:,1]-center[1],back[:,0]-center[0]))]
    front=back.copy();front[:,0]*=.20;front[:,1]=center[1]+(front[:,1]-center[1])*.70;front[:,2]=-3.32
    m=b.B()
    for i in range(len(back)):
        j=(i+1)%len(back);q=np.array([front[i],front[j],back[j],back[i]])
        normal=(q.mean(0)-np.array([0,center[1],q[:,2].mean()]));normal[2]=-.15
        q=prev.shape.orient(q,normal)
        # Two slanted cheek wells are part of the wedge, not a flat pig snout.
        if abs(back[i,0])>.65 and abs(back[j,0])>.65 and np.sign(back[i,0])==np.sign(back[j,0]):
            prev.shape.face_with_pockets(m,q,[[[.20,.20],[.75,.20],[.82,.70],[.24,.79]]],.065,P,D,W)
        else:m.face(q,P)
    m.face(front,P,normal=[0,0,-1])
    addition=dict(name='gondola_pointed_prow',groups=m.groups());addition['groups'],_=b.fix_tjunctions(addition['groups'])
    for g in addition['groups']:
        for t in g['corners']:
            for v in t:
                i=np.argmin(np.linalg.norm(back-v[:3],axis=1))
                if np.linalg.norm(back[i]-v[:3])<1e-5:v[:3]=back[i]
    metric(addition);obj['groups']=keep+addition['groups'];data['objects'].append(obj)


def inset_roof(data):
    """Clip actual roof triangles, lower their fields, join the exact cut edges."""
    obj=next(o for o in data['objects'] if 'Octagonal_upper' in o['name'])
    for side in (-1,1):
        outline=np.array([[.20,3.72],[.84,3.72],[1.00,3.96],[1.00,4.73],[.79,4.95],[.20,4.95]])
        # Author in positive-X reference coordinates for mirrored sides.
        center=outline.mean(0);planes=[]
        for a,c in zip(outline,np.roll(outline,-1,axis=0)):
            n=np.array([-(c-a)[1],(c-a)[0]]);off=n@a
            if n@center<off:n=-n;off=-off
            planes.append((n,off))
        outside=defaultdict(list);inside=[];canon={}
        def canonical(v):
            key=tuple(np.round(v[:3],8))
            if key not in canon:canon[key]=v[:3].copy()
            v[:3]=canon[key];return v
        for g in obj['groups']:
            for t in np.array(g['corners']):
                for v in t:canonical(v)
        def cut(poly,n,off,sign):
            result=[]
            for a,c in zip(poly,poly[1:]+poly[:1]):
                va=(n@np.array([side*a[0],a[2]])-off)*sign;vc=(n@np.array([side*c[0],c[2]])-off)*sign
                if va>=-1e-9:result.append(a.copy())
                if (va>1e-9 and vc< -1e-9) or (va< -1e-9 and vc>1e-9):result.append(canonical(a+(c-a)*(va/(va-vc))))
            return result
        def triang(poly):
            result=[]
            for i in range(1,len(poly)-1):
                t=np.array([poly[0],poly[i],poly[i+1]])
                if np.linalg.norm(np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]))>2e-11:result.append(t)
            return result
        for g in obj['groups']:
            for t in np.array(g['corners']):
                n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);n/=np.linalg.norm(n)
                if n[1]<.4 or t[:,1].min()<1.30 or (side*t[:,0]).max()<.2 or (side*t[:,0]).min()>1.0 or t[:,2].max()<3.72 or t[:,2].min()>4.95:
                    outside[g['material']].append(t);continue
                poly=list(t.copy())
                for plane,off in planes:
                    outside[g['material']]+=triang(cut(poly,plane,off,-1));poly=cut(poly,plane,off,1)
                    if not poly:break
                inside+=triang(poly)
        assert inside
        conformed=uv_mesh_seams.canonical([dict(material=P,corners=np.array(inside))])
        conformed,_=uv_mesh_seams.conform(conformed)
        inside=np.concatenate([g['corners'] for g in uv_mesh_seams.canonical(conformed)])
        edges=defaultdict(list)
        for t in inside:
            for a,c in zip(t,np.roll(t,-1,axis=0)):
                p=tuple(a[:3]);q=tuple(c[:3]);edges[tuple(sorted((p,q)))].append((a,c))
        boundary=[v[0] for v in edges.values() if len(v)==1]
        m=b.B();depth=.105
        for a,c in boundary:
            q=np.array([a[:3],c[:3],c[:3]-[0,depth,0],a[:3]-[0,depth,0]])
            # Each edge chart uses physical length, never stretches a square crop.
            length=np.linalg.norm(c[:3]-a[:3]);uv=np.array([[.55,.70],[.55+length*.15,.70],[.55+length*.15,.70-depth*.15],[.55,.70-depth*.15]])
            m.face(q,W,uv=uv)
        for t in inside:
            t=t.copy();t[:,1]-=depth;t[:,6:8]=np.c_[.05+(t[:,2]-3.72)*.20,.30+(side*t[:,0]-.20)*.20]
            prev.prev.prev.recalc(t);outside[D].append(t)
        obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in outside.items() if v]+m.groups()
        obj['groups']=uv_mesh_seams.canonical(obj['groups'])
        obj['groups'],_=uv_mesh_seams.conform(obj['groups'])
        obj['groups']=uv_mesh_seams.canonical(obj['groups'])


def fit_pylons(data):
    prev.PROOF.clear();b.OBJECTS.clear()
    for side,label in [(-1,'port'),(1,'star')]:
        prev.pad(data,'HpWeapon01' if side<0 else 'HpWeapon02','Root',0,side,[-.12,-3.75],.25,
                 lambda o:o['name']=='Canopy_seat_and_forward_belly')
        prev.pad(data,'HpWeapon05' if side<0 else 'HpWeapon06','bw_'+label+'_wingX02_lod1',1,1,[side*3.45,-.50],.25)
    for o in b.OBJECTS:prev.map_local(o)
    data['objects']+=copy.deepcopy(b.OBJECTS)


def rig(header,nodes,world):
    nodes=b.normalized_tree(nodes);tr,_=f.audit.transforms(nodes,('Sc_extend wing',0));names=f.component_map(nodes)
    fix=[];pris=[];rev=[];angle=math.radians(LOWER_ANGLE)
    for file,name in names.items():
        if name=='Root':continue
        side=-1 if 'port' in name else 1
        def record(parent,values):return parent.encode().ljust(64,b'\0')+name.encode().ljust(64,b'\0')+np.array(values,'<f4').tobytes()
        if 'wingX01' in name:
            offset=np.array([-side*UPPER_TRAVEL,0,0]);pris.append(record('Root',np.r_[offset,[0,0,0],np.eye(3).ravel(),-offset,0,1]))
        elif 'wingX02' in name:
            pivot=np.array([side*LOWER_PIVOT[0],*LOWER_PIVOT[1:]]);c,s=math.cos(angle*side),math.sin(angle*side)
            rotation=np.array([[c,-s,0],[s,c,0],[0,0,1]])
            rev.append(record('Root',np.r_[pivot,pivot,rotation.ravel(),[0,0,side],-angle,0]))
        else:
            r,t=tr[file.lower()];fix.append(record('Root',np.r_[t,r.ravel()]))
    cons=f.mesh.child(f.mesh.child(nodes[0],'Cmpnd'),'Cons')
    cons.children=[f.mesh.Node('Fix',b''.join(fix)),f.mesh.Node('Pris',b''.join(pris)),f.mesh.Node('Rev',b''.join(rev))]
    scripts=[]
    for script,reverse in [('Sc_extend wing',False),('Sc_launch extend',True)]:
        maps=[]
        for name in names.values():
            if 'wingX' not in name:continue
            flight=1 if 'X01' in name else -angle;values=[[0,flight],[1.5,0]] if not reverse else [[0,0],[5,0],[6.5,flight]]
            channel=f.folder('Channel',f.mesh.Node('Header',struct.pack('<IfI',len(values),-1,1)),f.mesh.Node('Frames',np.array(values,'<f4').tobytes()))
            maps.append(f.folder('Joint map '+str(len(maps)),f.mesh.Node('Parent name',b'Root\0'),f.mesh.Node('Child name',name.encode()+b'\0'),channel))
        scripts.append(f.folder(script,*maps))
    nodes[0].children=[n for n in nodes[0].children if n.name.lower()!='animation']+[f.folder('Animation',f.folder('Script',*scripts))]
    return b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_animated.cmp',animated=True)


def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'));manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    remove=['Lower_cockpit_to_arch','REAR_roof_service','Lower_blade_dual','Compact_lower_gondola','Square_pylon_HpWeapon01','Square_pylon_HpWeapon02','Square_pylon_HpWeapon05','Square_pylon_HpWeapon06']
    data['objects']=[o for o in data['objects'] if not any(n in o['name'] for n in remove)]
    lower_wings(data);lower_body(data);inset_roof(data)
    for o in data['objects']:
        if 'Wing_receiver_local_land' in o['name']:metric(o)
    b.OBJECTS.clear();arch_blends();data['objects']+=copy.deepcopy(b.OBJECTS);fit_pylons(data)
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={k:f.merge(v) for k,v in world.items()};header,nodes=f.mesh.read_tree(oldrig.old.shape.PINNED.read_bytes())
    data['sources'][str(prev.OUT/'geometry.json')]=f.digest(prev.OUT/'geometry.json')
    data['sources'][str(prev.prev.OUT/'geometry.json')]=f.digest(prev.prev.OUT/'geometry.json')
    manifest.update(revision='B04 UV/10',sources=data['sources'],total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),animated_export=rig(header,nodes,world),
        animation=dict(upper_inward=UPPER_TRAVEL,upper_vertical=0,upper_longitudinal=0,lower_up_degrees=LOWER_ANGLE),
        authored_changes=['Remove cockpit arrows and restore body-mounted guns','Low sloped bridges join unchanged arches into core','Lower wings derive from stepped upper blades','Slightly flatter lower gondola and pointed wedge with cheek wells','True cut-in rear roof wells, no equipment pads','Metric rear wing receiver UV'])
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat');manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    oldfit=json.loads((prev.OUT/'pylon_fit.json').read_text());replace={p['name'] for p in prev.PROOF};fit=[p for p in oldfit if p['name'] not in replace]+prev.PROOF
    manifest['square_mounts']=fit
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest);b.dump(OUT/'pylon_fit.json',fit)
    print('UV10',manifest['total_triangles'])

if __name__=='__main__':main()
