"""B04: integrated solid wing roots, faceted nacelle and native panel layout."""
import copy,json,shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_06 as prev
from scipy.spatial import ConvexHull
b=prev.b;f=prev.f;shape=prev.shape;P=prev.P;W=prev.W;D=prev.D
A=prev.A;G=b.G;K=prev.K;WP=f.mesh.crc('weaponplate2')
OUT=prev.OUT.parent/'b04_uv_07'

def recalc(t):
    n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);n/=np.linalg.norm(n);t[:,3:6]=n
    return n

def native_map(obj):
    """Continuous physical projections, no per-triangle normalization."""
    groups=defaultdict(list)
    for g in obj['groups']:
        for t in np.array(g['corners']):
            n=recalc(t);axis=np.argmax(abs(n));x,y,z=t[:,:3].T;ax=abs(x);mid=g['material']
            if mid in (WP,G):groups[mid].append(t);continue
            if mid==K:
                t[:,6:8]=[.035,.18]+t[:,6:8]*[.025,.60]
                groups[mid].append(t);continue
            if axis==1:q=np.c_[z,x]
            elif axis==0:q=np.c_[z,y]
            else:q=np.c_[x,y]
            # Pale bands on side walls with a consistent physical scale.
            if mid==W:
                t[:,6:8]=np.c_[.55+q[:,0]*.09,.92+(q[:,1]-(2.5 if axis==1 else 1.0))*.075]
            elif 'Wing_receiver' in obj['name']:
                if mid==D:t[:,6:8]=np.c_[.02+(z+3.2)*.125,.18+(y-.5)*.13]
                elif axis==1:t[:,6:8]=np.c_[.015+(z+3.2)*.125,.85+(ax-1.2)*.065]
                elif axis==0:t[:,6:8]=np.c_[.015+(z+3.2)*.125,.37+(y+.6)*.15]
                else:t[:,6:8]=np.c_[.45+(ax-1.1)*.13,.86+(y+.6)*.065]
            elif 'Faceted_lower' in obj['name']:
                if axis==1:t[:,6:8]=np.c_[.05+(z+2.85)*.17,.17+(x+1.91)*.14]
                elif axis==0:t[:,6:8]=np.c_[.05+(z+2.85)*.17,.86+(y+5.7)*.07]
                else:t[:,6:8]=np.c_[.45+x*.13,.86+(y+5.7)*.07]
            elif 'Unified_exhaust' in obj['name']:
                lo='Lower' in obj['name'];yy=y+(5.0 if lo else -.5);zz=z-(.32 if lo else 5.15)
                if axis==2:t[:,6:8]=np.c_[.57+x*.10,.91+yy*.06]
                else:t[:,6:8]=np.c_[.53+zz*.16,.88+(x if axis==1 else yy)*.075]
            else:t[:,6:8]=[.5,.88]+q*.08
            groups[mid].append(t)
    obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]

def shoulders():
    # Filled lower carrier is deliberate: the wing enters this hull volume.
    contour=np.array([[-3.25,-.53],[-3.25,.22],[-1.55,1.55],[-1.10,1.64],
                      [2.80,1.64],[3.70,1.02],[4.23,.38],[4.23,-.53]])
    hole=[[-1.54,.65],[-.94,1.18],[2.65,1.18],[3.43,.67],[3.43,.55],[-1.54,.55]]
    m=b.B();mapping=lambda q:np.c_[np.full(len(q),3.18),q[:,1],q[:,0]]
    loops=b.panel(m,contour,mapping,[1,0,0],[hole],P)
    b.recess(m,loops[1],mapping,[1,0,0],.34,D,W)
    outer=mapping(loops[0]);inner=outer.copy();inner[:,0]=1.10
    b.ribbon(m,outer,inner,P);m.face(inner,P,normal=[-1,0,0])
    # An asymmetric longitudinal ledge follows B04's stepped shoulder, not a
    # rectangular depression in the crown. It is sunk into the base shoulder.
    a=np.array([[1.52,1.51,-.96],[2.75,1.51,-.96],[2.75,1.51,2.72],[1.52,1.51,2.72]])
    c=a.copy();c[:,1]=1.79;c[0:2,2]+=.18;c[2:,2]-=.18
    b.loft(m,[a,c],P)
    for side,label in [(-1,'Port'),(1,'Starboard')]:b.add(label+'_Wing_receiver_B04_stepped_arch',b.mirror(m.groups(),side))

def gondola():
    m=b.B()
    rings=[b.octagon(-2.86,1.10,-5.55,-4.33,.25),
           b.octagon(-2.30,1.91,-5.73,-4.13,.38),
           b.octagon(-.40,1.91,-5.73,-4.13,.38),
           b.octagon(.32,1.74,-5.66,-4.20,.27)]
    b.loft(m,rings,P)
    b.add('Faceted_lower_carrier_and_wing_roots',m)
    return rings[-1]

def engines(data,lower_front):
    old=next(o for o in data['objects'] if o['name'].startswith('Upper_tapered_exhaust'))
    xyz=np.concatenate([np.array(g['corners'])[:,:,:3].reshape(-1,3) for g in old['groups']])
    xy=np.unique(np.round(xyz[np.isclose(xyz[:,2],5.15),:2],6),axis=0)
    xy=xy[ConvexHull(xy).vertices];upper=np.c_[xy,np.full(len(xy),5.15)]
    for front,label,owner,depth in [(upper,'Upper','bw_eng01_lod1',.79),(lower_front,'Lower','bw_eng02_lod1',.74)]:
        m=b.B();center=front.mean(0);rear=front.copy();rear[:,:2]=center[:2]+(front[:,:2]-center[:2])*.94;rear[:,2]+=depth
        b.loft(m,[front,rear],P,caps=False);m.face(front,P,normal=[0,0,-1])
        inner=rear.copy();inner[:,:2]=center[:2]+(rear[:,:2]-center[:2])*.80
        b.ribbon(m,rear,inner,P,face_normal=[0,0,1])
        deep=inner.copy();deep[:,2]-=.48
        b.ribbon(m,inner,deep,K,inward=True)
        # A continuous recessed grille and plain dark walls, no separate collar.
        uv=(deep[:,:2]-deep[:,:2].min(0))/np.ptp(deep[:,:2],axis=0)
        m.face(deep,G,normal=[0,0,1],uv=uv)
        b.add(label+'_Unified_exhaust',m,owner)

def wings(obj):
    lower='Lower_blade' in obj['name'];groups=defaultdict(list)
    for g in obj['groups']:
        for t in np.array(g['corners']):
            n=recalc(t);x,y,z=t[:,:3].T;ax=abs(x)
            if abs(n[1])>.65:
                # Actual native lower-wing chart: U follows chord, V inward.
                if lower:t[:,6:8]=np.c_[.0374+(z+2.6755)*.131,.0084+(5.17-ax)*.131]
                else:t[:,6:8]=np.c_[.0106+(z+2.98)*.118,.020+(7.10-ax)*.126]
                target=b.D if g['material']==D else P
            else:
                # Carry the physical long edge direction; retain depth at .13 UV/unit.
                along=z if abs(n[0])>abs(n[2]) else ax
                t[:,6:8]=np.c_[.45+along*.11,.92+(y+(5.2 if lower else .1))*.13]
                target=W
            groups[target].append(t)
    obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]

def roof(obj):
    groups=defaultdict(list)
    for g in obj['groups']:
        for t in np.array(g['corners']):
            n=recalc(t);x,y,z=t[:,:3].T;target=g['material']
            if target!=prev.METAL and t[:,1].mean()>1.10 and n[1]>.25:
                target=P
                # Native panel texture at one coherent density over roof facets.
                t[:,6:8]=np.c_[.015+(z+1.45)*.135,.16+(x+2.1)*.145]
            groups[target].append(t)
    obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]

def height(objects,x,z):
    best=-1e6
    for o in objects:
        for g in o['groups']:
            a=np.array(g['corners'])[:,:,:3];v0=a[:,1]-a[:,0];v1=a[:,2]-a[:,0]
            det=v0[:,0]*v1[:,2]-v0[:,2]*v1[:,0];dx=x-a[:,0,0];dz=z-a[:,0,2]
            ok=abs(det)>1e-9;safe=np.where(ok,det,1)
            u=(dx*v1[:,2]-dz*v1[:,0])/safe;v=(v0[:,0]*dz-v0[:,2]*dx)/safe
            good=ok&(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)
            if good.any():best=max(best,np.max(a[good,0,1]+u[good]*v0[good,1]+v[good]*v1[good,1]))
    assert best>-1e5,(x,z)
    return best

def pylons(data):
    proof=[]
    def pad(name,owner,x,z,w=.30,l=.43):
        objects=[o for o in data['objects'] if o['owner']==owner]
        samples=[height(objects,xx,zz) for xx in [x-w,x+w] for zz in [z-l,z+l]]
        bottom=min(samples)-.20;top=max(samples)+.14
        a=np.array([[x-w,bottom,z-l],[x+w,bottom,z-l],[x+w,bottom,z+l],[x-w,bottom,z+l]])
        c=a.copy();c[:,0]=x+(c[:,0]-x)*.78;c[:,2]=z+(c[:,2]-z)*.80;c[:,1]=top
        m=b.B();b.ribbon(m,a,c,P);m.face(a,P,normal=[0,-1,0]);m.face(c,WP,normal=[0,1,0],uv=np.array([[0,0],[1,0],[1,1],[0,1]]))
        b.add('Integrated_weapon_plate_'+name,m,owner)
        proof.append(dict(name=name,owner=owner,position=[x,top,z],base_depth=bottom,skin_heights=samples))
    pad('HpTurret01','Root',0,-.10,.28,.36)
    for side,label in [(-1,'port'),(1,'star')]:
        pad('HpWeapon0'+('3' if side<0 else '4'),'bw_'+label+'_wingX01_lod1',side*5.05,.15,.30,.40)
        pad('HpWeapon0'+('5' if side<0 else '6'),'bw_'+label+'_wingX02_lod1',side*3.45,-.50,.27,.34)
        pad('HpCM01' if side<0 else 'HpMine01','Root',side*1.45,3.58,.23,.30)
        # Hull guns sit perpendicular to the side, not tilted downwards.
        x=side*1.95;z=-3.75;y=-.05;m=b.B()
        a=np.array([[side*1.65,y-.28,z-.38],[side*1.65,y+.28,z-.38],[side*1.65,y+.28,z+.38],[side*1.65,y-.28,z+.38]])
        c=a.copy();c[:,0]=side*2.12;c[:,1]=y+(c[:,1]-y)*.76;c[:,2]=z+(c[:,2]-z)*.80
        b.ribbon(m,a,c,P);m.face(a,P,normal=[-side,0,0]);m.face(c,WP,normal=[side,0,0],uv=np.array([[0,0],[1,0],[1,1],[0,1]]))
        name='HpWeapon01' if side<0 else 'HpWeapon02';b.add('Integrated_side_weapon_plate_'+name,m)
        proof.append(dict(name=name,owner='Root',position=[side*2.12,y,z],normal=[side,0,0],base_x=side*1.65))
    b.dump(OUT/'pylon_reference.json',dict(source=str(prev.prev.NATIVE),sha256=f.digest(prev.prev.NATIVE),pylons=proof,texture='weaponplate2',status='Authored mounts; HP fitting remains provisional'))

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'));manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    original=copy.deepcopy(data)
    data['objects']=[o for o in data['objects'] if not any(s in o['name'] for s in ('Compact_lower','stepped_canopy_shoulder','Native_style_pylon','tapered_exhaust'))]
    for o in data['objects']:
        if 'wingX' in o['owner']:wings(o)
        elif 'Octagonal_upper' in o['name']:roof(o)
    b.OBJECTS.clear();shoulders();front=gondola();engines(original,front)
    for o in b.OBJECTS:native_map(o)
    data['objects']+=copy.deepcopy(b.OBJECTS);b.OBJECTS.clear();pylons(data)
    for o in b.OBJECTS:native_map(o)
    data['objects']+=b.OBJECTS
    data['sources'][str(prev.OUT/'geometry.json')]=f.digest(prev.OUT/'geometry.json')
    manifest.update(revision='B04 UV/07',sources=data['sources'],authored_changes=['Solid B04 stepped shoulder receiving wings','Faceted widened lower carrier intersects blade roots','No separate nozzle collars','Native continuous wing charts and roof panel density','Nine rooted weapon-plate mounts including four moving wing pylons'])
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat');manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    prev.OUT=OUT;prev.export()
if __name__=='__main__':main()
