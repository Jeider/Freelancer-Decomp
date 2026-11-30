"""Offline B04: angular integrated ducts, deeper pockets and cargo-only metal."""
import copy,json,shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_03 as old
import rh_fighter_f14_form as rh
b=old.b
OUT=old.OUT.parent/'b04_uv_04'
P=b.P; WALL=old.IDS['bronze']; FLOOR=old.IDS['graphite']; METAL=b.f.mesh.crc('metal03D')

def pocket(mesh,outline,hole,mapping,normal,depth):
    loops=b.panel(mesh,outline,mapping,normal,[hole],P)
    lip=mapping(loops[1]); center=lip.mean(0)
    inner=center+(lip-center)*.92-np.array(normal)*.12
    bottom=inner-np.array(normal)*(depth-.12)
    b.ribbon(mesh,lip,inner,WALL,inward=True)
    b.ribbon(mesh,inner,bottom,old.prev.BLACK,inward=True)
    mesh.face(bottom,FLOOR,normal=normal)

def shoulder():
    m=b.B()
    # Front collar and side arch share one watertight skin, not overlapping caps.
    profile=np.array([[-5.45,.13],[-3.05,.32],[-1.35,1.10],[-.85,1.30],
                      [1.80,1.30],[2.48,.98],[3.65,.12],[3.65,-.43],[-5.45,-.43]])
    def width(z):return np.interp(z,[-5.45,-3.05,3.65],[1.73,2.90,2.90])
    # Forward tapered section and rear planar field meet exactly at z=-3.05.
    rear=np.array([[-3.05,.32],*profile[2:8],[-3.05,-.43]])
    hole=[[-2.51,-.03],[-1.22,.79],[-.78,.98],[1.65,.98],[2.17,.70],[2.98,-.03]]
    pocket(m,rear,hole,lambda q:np.c_[np.full(len(q),2.90),q[:,1],q[:,0]],[1,0,0],.58)
    forward=np.array([[-5.45,.13],[-3.05,.32],[-3.05,-.43],[-5.45,-.43]])
    mapping=lambda q:np.c_[width(q[:,0]),q[:,1],q[:,0]]
    n=b.f.mesh.unit(np.array([1,0,-(2.90-1.73)/2.40]))
    pocket(m,forward,[[-5.05,-.07],[-3.4,.06],[-3.4,-.25],[-5.05,-.25]],mapping,n,.27)
    outer=mapping(profile)
    inner=outer.copy();inner[:,0]=np.interp(inner[:,2],[-5.45,-3.05,3.65],[1.35,1.55,1.55])
    # Introduce the matching split on the bottom rim, required by the outer fields.
    outer=np.insert(outer,8,[2.90,-.43,-3.05],axis=0)
    inner=np.insert(inner,8,[1.55,-.43,-3.05],axis=0)
    # Split the bent inner wall at the same station as the outside skin.
    m.face(inner[[0,1,8,9]],P,normal=[-1,0,0])
    m.face(inner[1:9],P,normal=[-1,0,0])
    b.ribbon(m,outer,inner,P)
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        b.add(label+'_Angular_integrated_front_and_arch',b.mirror(m.groups(),side))

def remap_new(obj):
    for g in obj['groups']:
        ts=np.array(g['corners'])
        for ids in old.components(ts,True):
            a=ts[ids].copy()
            patch={P:(.45,.855,.98,.975),WALL:(.45,.53,.75,.80),
                   FLOOR:(.24,.17,.675,.665),old.prev.BLACK:(.035,.12,.06,.82)}[g['material']]
            size=old.fit(a,patch)[1]
            if g['material']==P and max(size)/max(min(size),1e-5)<2:
                patch=(.46,.86,.61,.98)
            a[:,:,6:8]=old.fit(a,patch)[0]
            for t in a:
                u=t[1,6:8]-t[0,6:8];v=t[2,6:8]-t[0,6:8]
                if abs(u[0]*v[1]-u[1]*v[0])<1e-12:t[:,6:8]=old.fit(t[None],patch)[0][0]
            ts[ids]=a
        g['corners']=ts

def belly(obj):
    """Cut two service wells into the existing belly; no plate over a filled face."""
    retained=[]
    for g in obj['groups']:
        ts=np.array(g['corners']);keep=~np.all(np.isclose(ts[:,:,1],-.82),axis=1)
        retained.append(dict(g,corners=ts[keep]))
    m=b.B();outline=[[-1.7,-5.461],[1.7,-5.461],[1.91,-2.263],[1.7,-1.45],[-1.7,-1.45],[-1.915,-2.263]]
    holes=[]
    for side in [-1,1]:
        q=np.array([[.25,-5.02],[1.30,-5.02],[1.50,-2.40],[1.30,-1.88],[.25,-1.88]])
        q[:,0]*=side;holes.append(q.tolist())
    mapping=lambda q:np.c_[q[:,0],np.full(len(q),-.82),q[:,1]]
    loops=b.panel(m,outline,mapping,[0,-1,0],holes,P)
    for h in loops[1:]:
        lip=mapping(h);inner=lip.mean(0)+(lip-lip.mean(0))*.90+[0,.11,0]
        bottom=inner+[0,.17,0]
        b.ribbon(m,lip,inner,WALL,inward=True);b.ribbon(m,inner,bottom,old.prev.BLACK,inward=True)
        m.face(bottom,FLOOR,normal=[0,-1,0])
    new=dict(groups=m.groups());remap_new(new)
    obj['groups']=b.fix_tjunctions(retained+new['groups'])[0]

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True)
    data=json.loads((old.OUT/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((old.OUT/'manifest.json').read_text(encoding='utf8'))
    remove=('crowned_shoulders','Integrated_forward','closed_cabin_shoulder')
    data['objects']=[o for o in data['objects'] if not any(k in o['name'] for k in remove)]
    b.OBJECTS.clear();shoulder()
    for o in b.OBJECTS:remap_new(o)
    data['objects']+=b.OBJECTS
    belly(next(o for o in data['objects'] if o['name']=='Canopy_seat_and_forward_belly'))
    material=rh.f.audit.material_table([rh.MAT,rh.ENV])[METAL]
    tex=OUT/'metal03.png';material['image'].save(tex)
    data['materials'][str(METAL)]={**{k:v for k,v in material.items() if k!='image'},'image_path':tex.as_posix()}
    shutil.copyfile(old.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat')
    cargo_count=0;deepened=[]
    for obj in data['objects']:
        if obj['category'] in ('Immutable original cabin','Native rig helpers') or 'Angular_integrated' in obj['name']:continue
        name=obj['name'].lower();result=defaultdict(list);moves={}
        # Move complete inset beds and every shared wall vertex, preserving mouths.
        if 'wing' in name or 'compact_lower' in name:
            for g in obj['groups']:
                if g['material']!=FLOOR and not ('compact_lower' in name and g['material']==P):continue
                ts=np.array(g['corners'])
                for ids in old.components(ts,True):
                    a=ts[ids];n=np.cross(a[0,1,:3]-a[0,0,:3],a[0,2,:3]-a[0,0,:3]);n/=np.linalg.norm(n)
                    if abs(n[1])<.9:continue
                    if 'compact_lower' in name and not (n[1]<-.9 and abs(a[:,:,0]).max()<.65 and -5.66<a[:,:,1].mean()<-5.60):continue
                    for p in a[:,:,:3].reshape(-1,3):moves[tuple(p.round(5))]=p-n*.10
            if moves:deepened.append(obj['name'])
        for g in obj['groups']:
            ts=np.array(g['corners'])
            for t in ts:
                target=g['material'];p=t[:,:3];c=p.mean(0)
                normal=np.cross(p[1]-p[0],p[2]-p[0]);normal/=np.linalg.norm(normal)
                cargo=('octagonal' in name and np.max(abs(p[:,0]))<.96 and p[:,2].min()>.40 and p[:,2].max()<2.41
                       and p[:,1].min()>1.0 and np.dot(normal,np.array([0,1.5,1.3])-c)>-.001
                       and g['material'] in (b.E,old.prev.BLACK,METAL))
                cargo=cargo or ('baydoor' in name and normal[1]<-.8)
                if cargo:
                    target=METAL;cargo_count+=1
                    axis=np.argmax(abs(normal));axes=[i for i in range(3) if i!=axis]
                    t[:,6:8]=p[:,axes]/2.0
                if 'compact_lower' in name and abs(p[:,0]).max()<.65 and -5.66<c[1]<-5.60 and normal[1]<-.9:
                    target=FLOOR
                    t[:,6:8]=np.c_[.25+(p[:,0]+.58)*.32,.18+(p[:,2]+1.68)*.24]
                for v in t:
                    key=tuple(v[:3].round(5))
                    if key in moves:v[:3]=moves[key]
                if moves:
                    n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);n/=np.linalg.norm(n);t[:,3:6]=n
                result[target].append(t)
            
        obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in result.items()]
    data['sources'][(old.OUT/'geometry.json').as_posix()]=b.f.digest(old.OUT/'geometry.json')
    data['sources'][rh.MAT.as_posix()]=b.f.digest(rh.MAT)
    data['motion']={}
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={n:b.f.merge(gs) for n,gs in world.items()}
    header,nodes=b.f.mesh.read_tree(old.shape.PINNED.read_bytes())
    export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp')
    manifest.update(revision='B04 UV/04',export=export,sources=data['sources'],
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        cargo_metal_triangles=cargo_count,deepened_wings=deepened,external_cargo_library=str(rh.MAT),
        authored_changes=['Unified angular front and side duct, depth 0.58','Deeper wing beds with retained outer silhouette','Cargo-only native metal03D'])
    manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    manifest['external_prototype_palette']['sha256']=b.f.digest(OUT/'b04_review_palette.mat')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    print(json.dumps({'triangles':manifest['total_triangles'],'cargo':cargo_count,'deeper':deepened}))

if __name__=='__main__':main()
