"""LF47/09. Sliding leaves in the existing upper opening."""
from pathlib import Path
import numpy as np
import li_freighter_lf47_08 as prior
from li_freighter_lf47_08 import (NAME,DONOR,SHIP,CAP,DOORS,SUFFIX,FRONT,AFT,add,read,write,sha)

OUT=prior.OUT.parent/'lf47_09'
RELEASE=OUT/'release'
ASSETS=RELEASE/'assets'
BLEND=OUT/(NAME+'_09.blend')
TRAVEL=1.233
ORIGINS=dict(prior.ORIGINS)
for side,owner in zip((-1,1),DOORS):
    ORIGINS[owner]=[side*.7675,3.988,-2.0]


def split(rows,label,side):
    # The centre stripe keeps its original atlas coordinates. A slanted
    # join inside the plate blocks the sight line through the closed seam.
    sections={}
    faces=[]
    for mat,t in rows:
        corners=np.array(t)
        if label.startswith('Lid liner'):
            # Preserve clearance over the stationary lip for the whole stroke.
            corners[:,1]+=.034
        if min(side*corners[:,0])>0:
            faces.append([mat,corners.tolist()])
            continue
        if max(side*corners[:,0])<0:
            continue
        polygon=[]
        for j,b in enumerate(corners):
            a=corners[j-1]
            if a[0]*b[0]<0:
                lo,hi=(a,b) if a[0]<0 else (b,a)
                mid=lo+(hi-lo)*(-lo[0])/(hi[0]-lo[0])
                z=mid[2]
                if label=='Crown rib':
                    x=side*.015
                elif label=='Deck lid':
                    # The lid tapers. Keep the two cut faces parallel
                    # through the change of panel thickness at each station.
                    depth=prior.deck(z)-mid[1]
                    x=side*.005-.128*depth
                else:
                    x=side*.042
                cut=lo+(hi-lo)*(x-lo[0])/(hi[0]-lo[0])
                sections.setdefault(z,[]).append(cut[:3])
                polygon.append(cut.tolist())
            if b[0]*side>0:
                polygon.append(b.tolist())
        faces.append([mat,polygon])
    pairs=[sorted(np.unique(p,axis=0),key=lambda q:q[1]) for z,p in sorted(sections.items())]
    edge='metal03D' if label.startswith('Lid liner') else 'freighter1D'
    for (low,top),(end,high) in zip(pairs,pairs[1:]):
        p=np.array([top,high,end,low])
        uv=p[:,[2,1]]*.158+[.46,.11]
        add(faces,p,edge,uv,reverse=side>0)
    return faces


def build():
    if BLEND.exists() or (RELEASE/BLEND.name).exists():
        raise FileExistsError('Keep working source')
    RELEASE.mkdir(parents=True,exist_ok=True)
    release=prior.RELEASE
    manifest=read(release/'manifest.json')
    scene=release/prior.BLEND.name
    assert sha(scene)==read(release/'working.json')['sha256']
    assert sha(prior.BLEND)==manifest['blend']
    assert sha(release/'levels.json')==manifest['levels']
    assert sha(prior.OUT/'geometry.json')==read(prior.OUT/'review.json')['geometry']
    data=read(prior.OUT/'geometry.json')
    for path,digest in data['sources'].items():
        assert sha(Path(path))==digest
    for key in ('animated','review'):
        p=Path(manifest[key]['path'])
        assert sha(p)==manifest[key]['sha256'],'Inspect manual controls'
        data['sources'][str(p)]=sha(p)
    for p in (prior.BLEND,scene,release/'levels.json'):
        data['sources'][str(p)]=sha(p)
    rows=[row for row in data['objects'] if row['owner'] not in DOORS]
    for s,owner,prefix in zip((-1,1),DOORS,('L ','R ')):
        for row in data['objects']:
            if row['owner'] not in DOORS:
                continue
            label=row['label']
            if label.endswith('Edge rib'):
                if label.startswith(prefix):
                    rows.append(dict(row,owner=owner))
                continue
            faces=split(row['faces'],label,s)
            rows.append(dict(label=prefix+label,owner=owner,faces=faces))
    data.pop('angle')
    data.update(objects=rows,origins=ORIGINS,travel=TRAVEL)
    write(OUT/'geometry.json',data)
    print(len(rows),'meshes',sum(len(t)-2 for r in rows for m,t in r['faces']),'triangles')


if __name__=='__main__':
    build()
