"""Pinned user review, original nose UV and local coplanar-overlap audit."""
import json,shutil
from collections import defaultdict
from pathlib import Path
import numpy as np
import bw_elite_b04_uv_10 as prev
b=prev.b;f=prev.f
REF=prev.OUT.parents[1]/'references/uv_11_user_review'
OUT=prev.OUT.parent/'b04_uv_11'

def overlap(a,c):
    poly=list(a);center=c.mean(0)
    for p,q in zip(c,np.roll(c,-1,axis=0)):
        n=np.array([-(q-p)[1],(q-p)[0]]);off=n@p
        if n@center<off:n=-n;off=-off
        result=[]
        for v,w in zip(poly,poly[1:]+poly[:1]):
            s=n@v-off;t=n@w-off
            if s>=0:result.append(v)
            if (s>0 and t<0) or (s<0 and t>0):result.append(v+(w-v)*s/(s-t))
        poly=result
        if len(poly)<3:return 0
    a=np.array(poly)
    return abs(np.sum(a[:,0]*np.roll(a[:,1],-1)-a[:,1]*np.roll(a[:,0],-1)))*.5

def coplanar(objects):
    planes=defaultdict(list)
    for o in objects:
        if o['category'] in ('Native rig helpers','Immutable original cabin'):continue
        for g in o['groups']:
            for t in np.array(g['corners']):
                p=t[:,:3];n=np.cross(p[1]-p[0],p[2]-p[0]);n/=np.linalg.norm(n)
                if n[np.argmax(abs(n))]<0:n=-n
                key=tuple(np.round(np.r_[n,n@p[0]],6));axes=[i for i in range(3) if i!=np.argmax(abs(n))]
                planes[key].append((o['name'],p[:,axes],p))
    found=defaultdict(float)
    for entries in planes.values():
        for i,(name,a,p) in enumerate(entries):
            for other,c,q in entries[i+1:]:
                if name==other:continue
                area=overlap(a,c)
                if area>1e-7:found[tuple(sorted((name,other)))]+=area
    return [dict(parts=k,projected_overlap_area=v) for k,v in found.items()]

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);REF.mkdir(parents=True,exist_ok=True)
    images=['5g7onO','wKCehc','c6ds5m','RaMwFx','hnwMhC','pwiqRP','p2PDW0','vVKXlE','SvEo3q']
    refs=[]
    for i,n in enumerate(images,1):
        src=Path('C:/Users/Freel/AppData/Local/Temp')/('codex-clipboard-'+n+'.png');dest=REF/f'image_{i:02d}.png'
        if not dest.exists():shutil.copyfile(src,dest)
        refs.append(dict(path=str(dest),sha256=f.digest(dest)))
    b.dump(REF/'manifest.json',refs)
    native=Path('D:/Games/FL_MOD/DATA/ships/border_world/bw_elite/bw_elite.cmp')
    scene,mats,_=f.audit.load(dict(model=str(native),materials=['ships/border_world/bw_ships.mat','fx/envmapbasic.mat']),('Sc_extend wing',0))
    nose=[]
    for g in scene:
        a=np.array(g['corners']);mask=a[:,:,2].mean(1)<-5
        if mask.any():nose.append(dict(part=g['part'],material=dict(name=mats[g['material']]['name']),triangles=a[mask]))
    b.dump(OUT/'original_nose_uv.json',dict(path=str(native),sha256=f.digest(native),parts=nose))
    for g in nose:
        a=g['triangles'];print(g['part'],g['material']['name'],len(a))
        for t in a:
            print('xyzuv',np.round(t[:,[0,1,2,6,7]],4).tolist())
    data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'))
    overlaps=coplanar(data['objects']);b.dump(OUT/'before_coplanar.json',overlaps)
    print('OVERLAPS',json.dumps(overlaps))
    print('OBJECTS')
    for o in data['objects']:
        if o['category']=='Native rig helpers':continue
        a=np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in o['groups']]);print(o['name'],a.min(0).round(3),a.max(0).round(3))

if __name__=='__main__':main()
