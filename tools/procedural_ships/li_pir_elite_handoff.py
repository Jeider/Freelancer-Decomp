from collections import Counter
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull
import bh_freighter_collision as bc
from li_pir_elite_release import (
    WORK,SHIP,REVIEW,DONOR,ASSETS,TAIL,DAMAGE,WINGS,ORIGINS,physical,cap_path,sha,read,save,crc,extract)

def hulls(path):
    chunks=bc.sur_parts(path.read_bytes())
    return {pid:bc.read_hulls(blob) for pid,records in chunks for tag,blob in records if tag==b'surf'}

def coverage(rows,key,points):
    selected=[np.asarray(p) for k,p in rows if k==key]
    assert selected
    minimum=np.full(len(points),1.e8)
    for p in selected:
        eq=ConvexHull(p).equations
        gap=np.max(points@eq[:,:3].T+eq[:,3],axis=1)
        minimum=np.minimum(minimum,gap)
    assert minimum.max()<.0006,(key,minimum.max(),points[minimum.argmax()])
    return float(minimum.max())

data=read(WORK/'levels.json')
sur=hulls(SHIP.with_suffix('.sur'))
root=sur[crc('Root')]
tested={}
for part in ['Root',*DAMAGE]:
    vertices=np.unique(np.vstack([np.asarray(t)[:,:3] for o in data['ship'][0]
                         if physical(o['part'])==part for m,t in o['faces']]),axis=0)
    tested[part]=dict(ship=coverage(root,crc(part),vertices),
                       shield=coverage(root,crc('HpMount'),vertices))
    if part in DAMAGE:
        local=vertices-ORIGINS[part]
        tested[part]['separated']=coverage(sur[crc(part)],crc(part),local)
        wounds=np.vstack([np.asarray(t)[:,:3] for o in data['caps'][part][0] for m,t in o['faces']])
        tested[part]['survivor']=coverage(hulls(cap_path(part).with_suffix('.sur'))[0],0,wounds-ORIGINS[part])
anchors=Counter(tuple(p) for paths in data['lines'].values() for segment in paths for p in segment)
assert min(anchors.values())>=2
before={h['name']:h for h in extract(DONOR)['hardpoints']}
after={h['name']:h for h in extract(SHIP)['hardpoints']}
assert before.keys()==after.keys()
changes={k:[before[k]['owner'],after[k]['owner']] for k in before if before[k]['owner']!=after[k]['owner']}
for name,row in before.items():
    for field in row['tree']['children']:
        if field['name']=='Position' or (name.startswith('Dp') and field['name']=='Orientation'):
            continue
        assert field in after[name]['tree']['children']
parts=read(WORK/'manifest.json')
assert len({r['salt'] for r in [parts['animated'],parts['review'],*parts['caps'].values()]})==7
assert len(list(ASSETS.iterdir()))==12
assert all(p.suffix in ('.sur','.3db','.cmp') for p in ASSETS.iterdir())
for path,digest in parts['source'].items():
    assert sha(Path(path))==digest
for path,digest in read(WORK/'template_check.json')['original'].items():
    assert sha(Path(path))==digest
caps={p:[sum(len(o['faces']) for o in lod) for lod in cap] for p,cap in data['caps'].items()}
print('LOD0 SUR coverage / owner changes',len(tested),changes)
print('Debris interfaces',caps)
print('SHA256',sha(SHIP),sha(WORK/'li_pir_elite.blend'))
save('handoff.json',dict(coverage=tested,owner_changes=changes,damage_triangles=caps,
                         files={p.name:sha(p) for p in ASSETS.iterdir()}),2)
