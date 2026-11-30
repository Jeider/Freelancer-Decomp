"""Native atlas composition for the accepted static B04/07; offline only."""
import copy
import json
import shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04 as b
import bw_elite_b04_03 as shape

OUT=b.OUT.parent/'b04_uv_01'
OLD=b.OUT.parent/'b04_07'
REF=b.TOPIC/'elite/references/native_uv'
P,D,E,A,G=3526781,4066996893,96856615,517756900,254424827
# Deliberately chosen native panels, excluding atlas margins and unrelated art.
PALE=[(.455,.865,.735,.975),(.755,.865,.985,.975),(.455,.535,.735,.660)]
PLATE=[(.315,.030,.975,.198),(.025,.250,.260,.465),(.565,.755,.800,.935)]
DARK=(.013,.355,.035,.900)
STRAP=(.145,.673,.495,.700)
ORANGE=(.345,.390,.408,.790)

def clip(poly,axis,edge,keep):
    out=[]
    for a,c in zip(poly,poly[1:]+poly[:1]):
        va=(a[axis]-edge)*keep;vc=(c[axis]-edge)*keep
        if va>=-1e-9:out.append(a)
        if (va>1e-9 and vc< -1e-9) or (va< -1e-9 and vc>1e-9):
            out.append(a+(c-a)*((edge-a[axis])/(c[axis]-a[axis])))
    return out

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads((OLD/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((OLD/'manifest.json').read_text(encoding='utf8'))
    row=json.loads((b.reference.a.OUT/'ships/bw_elite_pir/source.json').read_text(encoding='utf8'))
    row['model']=shape.PINNED.as_posix()
    _,mats,_=b.reference.a.source.load(row,pose=('Sc_extend wing',0))
    for mid,m in mats.items():
        path=None
        if m.get('image') is not None:
            path=REF/(m['texture'].rsplit('.',1)[0]+'.png');path.parent.mkdir(parents=True,exist_ok=True)
            if not path.exists():m['image'].save(path)
        data['materials'][str(mid)]={k:m[k] for k in ['name','texture','colour','kind']}
        data['materials'][str(mid)]['image_path']=path.as_posix() if path else None
    audits=[]
    for obj in data['objects']:
        if obj['category'] in ('Immutable original cabin','Native rig helpers'):continue
        groups=defaultdict(list);old_area=0;new_area=0
        points=np.concatenate([np.array(g['corners'])[...,:3].reshape(-1,3) for g in obj['groups']])
        bounds=(points.min(axis=0),points.max(axis=0))
        for g in obj['groups']:
            mid=g['material']
            for tri in np.array(g['corners']):
                normal=np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3]);area=np.linalg.norm(normal)/2
                old_area+=area
                if mid==G:
                    groups[mid].append(tri);new_area+=area;continue
                axis=int(np.argmax(np.abs(normal)));axes=[i for i in range(3) if i!=axis]
                # Along the side, long direction is Z; top/bottom share X/Z charts.
                if axis==0:axes=[2,1]
                if mid in (D,E):
                    patch=DARK if mid==D else STRAP
                    if mid==D:
                        uv=(tri[:,axes]-bounds[0][axes])/np.maximum(bounds[1][axes]-bounds[0][axes],.001)
                    else:uv=np.clip((tri[:,6:8]-.12)/.76,0,1)
                    tri[:,6:8]=np.array(patch[:2])+uv*(np.array(patch[2:])-patch[:2])
                    groups[E if mid==D else A].append(tri);new_area+=area;continue
                sizes=[2.6,1.65] if axis==1 else [2.6,1.2]
                kind='pale';target=P
                if mid==D:kind='dark';target=E;sizes=[3.2,2.6]
                elif mid==E:kind='vane';target=A;sizes=[3.2,2.6]
                elif mid==A:kind='orange';target=P
                # Material boundaries identify the authored recesses and lips.
                lower=np.floor(tri[:,axes].min(axis=0)/sizes).astype(int)
                upper=np.floor((tri[:,axes].max(axis=0)-1e-8)/sizes).astype(int)
                upper=np.maximum(upper,lower)
                for i in range(lower[0],upper[0]+1):
                    for j in range(lower[1],upper[1]+1):
                        poly=list(tri.copy())
                        for ax,cell,size in zip(axes,[i,j],sizes):
                            poly=clip(poly,ax,cell*size,1) if poly else []
                            poly=clip(poly,ax,(cell+1)*size,-1) if poly else []
                        if len(poly)<3:continue
                        patch=PALE[(abs(i)+abs(j))%3]
                        if kind=='dark':patch=DARK
                        elif kind=='vane':patch=STRAP
                        elif kind=='orange':patch=ORANGE
                        elif axis==1 and abs(i)%3==1:target=A;patch=PLATE[0]
                        else:target=P
                        if kind=='dark':target=E
                        elif kind=='vane':target=A
                        elif kind=='orange':target=P
                        for v in poly:
                            u=(v[axes[0]]-i*sizes[0])/sizes[0];w=(v[axes[1]]-j*sizes[1])/sizes[1]
                            v[6:8]=[patch[0]+u*(patch[2]-patch[0]),patch[1]+w*(patch[3]-patch[1])]
                        for n in range(1,len(poly)-1):
                            t=np.array([poly[0],poly[n],poly[n+1]])
                            ar=np.linalg.norm(np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]))/2
                            if ar<1e-10:continue
                            groups[target].append(t);new_area+=ar
        assert abs(old_area-new_area)<1e-6,(obj['name'],old_area,new_area)
        obj['groups']=[dict(material=m,corners=np.array(ts)) for m,ts in groups.items()]
        for g in obj['groups']:
            g['corners'][...,:3]=g['corners'][...,:3].round(5)
            p=g['corners'][...,:3]
            g['corners']=g['corners'][np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-8]
        obj['groups'],splits=b.fix_tjunctions(obj['groups'])
        for g in obj['groups']:
            p=g['corners'][...,:3].astype('<f4').astype(float)
            keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-8
            g['corners']=g['corners'][keep]
        audits.append(dict(name=obj['name'],original_area=old_area,remapped_area=new_area))
    data['motion']={};data['sources'][(OLD/'geometry.json').as_posix()]=b.f.digest(OLD/'geometry.json')
    world={}
    for obj in data['objects']:
        for g in obj['groups']:world.setdefault(obj['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={n:b.f.merge(gs) for n,gs in world.items()}
    header,nodes=b.f.mesh.read_tree(shape.PINNED.read_bytes())
    export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp')
    manifest.update(revision='B04 UV/01',stage='Native material review; static accepted B04/07 shape',sources=data['sources'],export=export,
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        animation_status='Rejected motion study excluded; no animation in this deliverable',
        authored_changes=['Native atlas UV-only subdivisions','Dark engine-atlas valleys inside recesses','Pale native plates and local orange trims'],surface_area_checks=audits)
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    print(json.dumps({'out':str(OUT),'triangles':manifest['total_triangles']}))

if __name__=='__main__':main()
