"""B04 review: surface-fitted square pads and coherent local transitions."""
import copy,json,shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_08 as prev
b=prev.b;f=prev.f;P=prev.P;D=prev.D;W=prev.W
A=prev.prev.A;WP=prev.prev.WP;shape=prev.prev.shape
OUT=prev.OUT.parent/'b04_uv_09'
PROOF=[]

def intersections(objects,axis,at):
    """Exact ray/triangle coordinate on the two axes of the mount plane."""
    axes=[i for i in range(3) if i!=axis];hits=[]
    for o in objects:
        for g in o['groups']:
            a=np.array(g['corners'])[:,:,:3];q=a[:,:,axes];v0=q[:,1]-q[:,0];v1=q[:,2]-q[:,0];d=np.asarray(at)-q[:,0]
            det=v0[:,0]*v1[:,1]-v0[:,1]*v1[:,0];safe=np.where(abs(det)>1e-10,det,1)
            u=(d[:,0]*v1[:,1]-d[:,1]*v1[:,0])/safe;v=(v0[:,0]*d[:,1]-v0[:,1]*d[:,0])/safe
            ok=(abs(det)>1e-10)&(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)
            vals=a[:,0,axis]+u*(a[:,1,axis]-a[:,0,axis])+v*(a[:,2,axis]-a[:,0,axis]);hits.extend(vals[ok])
    assert hits,(axis,at)
    return min(hits),max(hits)

def pad(data,name,owner,axis,side,center,half,select=None):
    objects=[o for o in data['objects'] if o['owner']==owner and (select is None or select(o))]
    axes=[i for i in range(3) if i!=axis];foot=np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*half+center
    ends=[intersections(objects,axis,p) for p in foot]
    skin=np.array([v[1] if side>0 else v[0] for v in ends])
    samples=[intersections(objects,axis,[x,y]) for x in np.linspace(center[0]-half,center[0]+half,13)
             for y in np.linspace(center[1]-half,center[1]+half,13)]
    # A flat square root must also enter a concave host between the corners.
    root=(min(v[1] for v in samples)-.012 if side>0 else max(v[0] for v in samples)+.012)
    inside=np.full(4,root)
    cap_pos=(skin.max() if side>0 else skin.min())+side*.13
    a=np.zeros((4,3));a[:,axes]=foot;a[:,axis]=inside
    c=a.copy();c[:,axes]=np.array(center)+(foot-center)*.76;c[:,axis]=cap_pos
    m=b.B();b.ribbon(m,a,c,P);normal=np.eye(3)[axis]*side
    m.face(a,P,normal=-normal);m.face(c,WP,normal=normal,uv=np.array([[0,0],[1,0],[1,1],[0,1]]))
    b.add('Square_pylon_'+name,m,owner)
    PROOF.append(dict(name=name,axis=axis,side=side,owner=owner,square_base=2*half,square_cap=2*half*.76,
                      skin=skin,base=inside,opposite=[v[0] if side>0 else v[1] for v in ends],cap=cap_pos))
    assert all(side*(inside[i]-(v[0] if side>0 else v[1]))>.015 for i,v in enumerate(ends)),name

def pylons(data):
    pad(data,'HpTurret01','Root',1,1,[0,-.10],.28)
    for side,label in [(-1,'port'),(1,'star')]:
        pad(data,'HpWeapon0'+('3' if side<0 else '4'),'bw_'+label+'_wingX01_lod1',1,1,[side*5.05,.15],.27)
        pad(data,'HpWeapon0'+('5' if side<0 else '6'),'bw_'+label+'_wingX02_lod1',1,1,[side*3.45,-.50],.25)
        pad(data,'HpWeapon01' if side<0 else 'HpWeapon02','Root',0,side,[0,-3.90],.22,
            lambda o:o['name']==('Port' if side<0 else 'Starboard')+'_Lower_cockpit_to_arch_transition')
        pad(data,'Keel_port' if side<0 else 'Keel_star','Root',0,side,[-2.58,.25],.23,
            lambda o:'Detailed_native_profile_keel' in o['name'])

def lower_cheeks():
    m=b.B();outline=[[-5.4,.05],[-2.94,.50],[-2.65,.34],[-2.85,-.82],[-5.4,-.82]]
    hole=[[-4.9,-.55],[-3.14,-.16],[-3.18,-.62]]
    slope=.95/2.5
    mapping=lambda q:np.c_[1.80+(q[:,0]+5.4)*slope,q[:,1],q[:,0]]
    normal=np.array([1,0,-slope]);normal/=np.linalg.norm(normal)
    loops=b.panel(m,outline,mapping,normal,[hole],P);b.recess(m,loops[1],mapping,normal,.08,D,W)
    a=mapping(loops[0]);c=a-normal*.22;b.ribbon(m,a,c,W);m.face(c,P,normal=-normal)
    for s,label in [(-1,'Port'),(1,'Starboard')]:b.add(label+'_Lower_cockpit_to_arch_transition',b.mirror(m.groups(),s))

def lower_prow(data):
    obj=next(o for o in data['objects'] if o['name'].startswith('Compact_lower_gondola'))
    xyz=np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in obj['groups']]);zmin=xyz[:,2].min()
    groups=[];edges=defaultdict(list)
    for g in obj['groups']:
        a=np.array(g['corners']);a=a[~np.all(np.isclose(a[:,:,2],zmin),axis=1)]
        if len(a):groups.append(dict(material=g['material'],corners=a))
        for t in a:
            points=[tuple(p[:3]) for p in t]
            for p,q in zip(points,points[1:]+points[:1]):edges[tuple(sorted((p,q)))].append((p,q))
    back=np.unique(np.array([p for v in edges.values() if len(v)==1 for p in v[0]]),axis=0)
    assert np.allclose(back[:,2],zmin)
    center=(back[:,:2].min(0)+back[:,:2].max(0))/2
    def order(ring):return ring[np.argsort(np.arctan2(ring[:,1]-center[1],ring[:,0]-center[0]))]
    back=order(back);front=back.copy();front[:,:2]=center+(front[:,:2]-center)*.87;front[:,2]=-2.91
    m=b.B();b.loft(m,[front,back],P,caps=False)
    mapping=lambda q:np.c_[q[:,0],q[:,1],np.full(len(q),-2.91)]
    hole=[[-.42,-5.33],[-.10,-5.33],[-.10,-4.96],[-.42,-5.02]]
    holes=[hole,(np.array(hole)*[-1,1]).tolist()]
    loops=b.panel(m,front[:,:2],mapping,[0,0,-1],holes,P)
    for h in loops[1:]:b.recess(m,h,mapping,[0,0,-1],.075,D,W)
    addition=dict(name='Lower_gondola_angular_front_with_twin_wells',groups=m.groups())
    addition['groups'],_=b.fix_tjunctions(addition['groups'])
    # Native boundary coordinates remain exact; do not remesh the old curved pod.
    for g in addition['groups']:
        for t in g['corners']:
            for v in t:
                i=np.argmin(np.linalg.norm(back-v[:3],axis=1))
                if np.linalg.norm(back[i]-v[:3])<1e-5:v[:3]=back[i]
    map_local(addition)
    obj['groups']=groups+addition['groups']

def rear_crown(data):
    root=[o for o in data['objects'] if 'Octagonal_upper' in o['name']]
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        # Stay wholly on the roof, leaving side grille apertures unobstructed.
        outline=np.array([[.18,2.80],[.85,2.80],[1.04,3.06],[1.04,3.78],[.81,4.08],[.18,4.08]])
        outline[:,1]+=.90
        heights=np.array([intersections(root,1,[side*x,z])[1] for x,z in outline])
        def mapping(q):
            y=[intersections(root,1,[side*x,z])[1]+.10 for x,z in q]
            return np.c_[q[:,0]*side,y,q[:,1]]
        m=b.B();hole=[[.35,3.02],[.70,3.02],[.83,3.20],[.83,3.64],[.67,3.83],[.35,3.83]]
        hole=np.asarray(hole)+[0,.90]
        loops=b.panel(m,outline,mapping,[0,1,0],[hole],P)
        b.recess(m,loops[1],mapping,[0,1,0],.045,D,W)
        top=mapping(loops[0]);lower=top.copy()
        # The root enters the curved roof between its corners as well.
        floor=min(intersections(root,1,[side*x,z])[1] for x in np.linspace(.18,1.04,13) for z in np.linspace(3.70,4.98,13))-.02
        lower[:,1]=floor
        b.ribbon(m,top,lower,P);m.face(lower,P,normal=[0,-1,0])
        b.add(label+'_REAR_roof_service_transition',m)

def map_local(obj):
    """Connected physical projections: no tiling grid or per-face UV fitting."""
    groups=defaultdict(list);name=obj['name']
    vertices=np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in obj['groups']])
    origin=(vertices.min(0)+vertices.max(0))*.5
    for g in obj['groups']:
        for t in np.array(g['corners']):
            if g['material']==WP:groups[WP].append(t);continue
            n=prev.prev.recalc(t);axis=int(np.argmax(abs(n)));x,y,z=t[:,:3].T
            # Correct the scale of projected surface length on oblique faces.
            if axis==0:q=np.c_[z,y]
            elif axis==1:q=np.c_[z,x]
            else:q=np.c_[x,y]
            anchor=origin[[2,1] if axis==0 else ([2,0] if axis==1 else [0,1])]
            target=g['material']
            if 'Detailed_native' in name:
                q=np.c_[z+2.263,-y-.49] if axis==0 else q+np.array([1.0,3.0])
                uv=np.array([.03,.17])+q*.13
            elif 'Canopy_seat' in name:
                q=np.c_[z+5.461,x+1.915] if axis==1 else (np.c_[z+5.461,y+.82] if axis==0 else np.c_[x+1.915,y+.82])
                uv=np.array([.025,.20])+q*.13
            elif 'Short_B04_arch' in name:
                q=np.c_[y+.1,z+2.94] if axis==0 else (np.c_[x if axis==1 else y,z] if axis==1 else np.c_[x,y])
                if axis==0:uv=np.array([.55,.49])+q*.105
                else:uv=np.array([.55,.49])+(q-anchor)*.105
                if target==P:target=A
            elif 'Lower_cockpit' in name:
                uv=np.c_[.035+(z+5.4)*.145,.42+(y+.82)*.145] if axis==0 else np.array([.45,.70])+(q-anchor)*.145
            elif 'Lower_gondola_angular' in name:
                uv=np.c_[.45+x*.15,.52+(y+5.48)*.15] if axis==2 else np.array([.55,.85])+(q-np.array([-2.65,0]))*.10
            elif 'REAR_roof' in name:
                uv=np.c_[.05+(z-3.7)*.28,.70+(x*side_of(obj)-.18)*.22] if axis==1 else np.array([.55,.85])+(q-anchor)*.12
            else:
                # Small square mount side faces use one calm pale plate crop.
                uv=np.array([.70,.92])+(q-anchor)*.12
            if target==W:
                uv=np.array([.64,.71])+(q-anchor)*.10
            if target==D:
                # Retain the darker exterior material and a panel-sized field.
                uv=uv.copy()
            t[:,6:8]=uv;groups[target].append(t)
    obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]

def side_of(obj):return -1 if obj['name'].startswith('Port') else 1

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'));manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    data['objects']=[o for o in data['objects'] if not any(s in o['name'] for s in ('Integrated_weapon_plate','Integrated_side_weapon_plate','Cockpit_recessed_cheek'))]
    for o in data['objects']:
        if any(s in o['name'] for s in ('Canopy_seat','Detailed_native_profile','Short_B04_arch')):map_local(o)
    lower_prow(data)
    b.OBJECTS.clear();lower_cheeks();rear_crown(data)
    for o in b.OBJECTS:map_local(o)
    data['objects']+=copy.deepcopy(b.OBJECTS);b.OBJECTS.clear();pylons(data)
    for o in b.OBJECTS:map_local(o)
    data['objects']+=b.OBJECTS
    data['sources'][str(prev.OUT/'geometry.json')]=f.digest(prev.OUT/'geometry.json')
    art=b.TOPIC/'elite/references/b04_shape_review/rear_perspective.png';data['sources'][str(art)]=f.digest(art)
    manifest.update(revision='B04 UV/09',sources=data['sources'],square_mounts=PROOF,
                    authored_changes=['Square surface-fitted pylons with measured opposite-shell clearance','Lower cockpit triangle transitions','Coherent keel, belly and arch mapping','Angular lower prow with actual recesses','Rear roof geometry replaces side-overhanging CM/Mine pads; grille openings unobstructed'])
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat');manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest);b.dump(OUT/'pylon_fit.json',PROOF)
    prev.prev.prev.OUT=OUT;prev.prev.prev.export()
if __name__=='__main__':main()
