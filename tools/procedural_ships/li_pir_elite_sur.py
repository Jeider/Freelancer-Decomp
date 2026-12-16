"""DX06 static flight hulls and individual components in local coordinates."""
from collections import defaultdict
import struct
import numpy as np
from scipy.spatial import ConvexHull
import bh_freighter_collision as bc
from li_pir_elite_release import (
    WORK,SHIP,REVIEW,DONOR,TAIL,DAMAGE,WINGS,ORIGINS,physical,cap_path,sha,read,save,crc)

HEADER=b'vers'+struct.pack('<f',2.)


def equipment(groups,model=SHIP,review=REVIEW):
    old=bc.native.hardpoints(bc.native.tree(DONOR)[1])
    hp=bc.native.hardpoints(bc.native.tree(model)[1])
    extended=bc.native.hardpoints(bc.native.tree(review)[1],None)
    assert hp.keys()==extended.keys()==old.keys()
    assert all(np.linalg.norm(h['position']-extended[k]['position'])<.00001 for k,h in hp.items())
    ids={crc(k):k for k in old}
    shapes=defaultdict(list)
    for pid,chunks in bc.sur_parts(DONOR.with_suffix('.sur').read_bytes()):
        if pid!=crc('Root'):
            continue
        for tag,blob in chunks:
            if tag==b'surf':
                for key,p in bc.read_hulls(blob):
                    if key in ids:
                        shapes[ids[key]].append(p)
    assert 'hpmount' in shapes
    hpid=defaultdict(set)
    sources=[]
    for k,h in hp.items():
        if k=='hpmount':
            continue
        donor=k
        if k not in shapes:
            family=k.rstrip('0123456789')
            donor=next((m for m in shapes if m.rstrip('0123456789')==family),None)
        if not donor:
            continue
        owner=physical(h['owner'])
        anchor=old[donor]
        for pts in shapes[donor]:
            local=(pts-anchor['position'])@np.linalg.inv(anchor['orientation']).T
            world=local@h['orientation'].T+h['position']
            groups[owner].append(bc.sur.make_hull(world,crc(k)))
            hpid[owner].add(crc(k))
        sources.append(dict(name=h['name'],owner=owner,from_hp=anchor['name']))
    return hpid,sources


def shield(hulls):
    points=np.concatenate([h.points for h in hulls])
    center=(points.min(0)+points.max(0))/2
    hull=bc.sur.make_hull(center+(points-center)*1.06,crc('HpMount'))
    equations=ConvexHull(hull.points).equations
    assert np.max(points@equations[:,:3].T+equations[:,3])<.0002
    return hull



def regions(data):
    batches=defaultdict(list)
    for o in data:
        owner=physical(o['part'])
        name=o['label']
        axis=2
        if owner in WINGS:
            key,count,axis='Wing',5,0
        elif owner==TAIL:
            if name in ('Fin','Fin relief'):
                key,count='Fin',3
            else:
                key,count='Casing',5
        elif owner!='Root':
            key,count='Bell',3
        elif name.startswith(('Defender','Cockpit')):
            key,count='Cockpit',3
        elif name=='Airframe':
            key,count='Hull',7
        else:
            key,count='Deck',3
        batches[owner,key,count,axis].extend(np.asarray(t)[:,:3] for m,t in o['faces'])
    groups=defaultdict(list)
    sections=[]
    for (owner,key,count,axis),tris in batches.items():
        hulls=bc.section(np.array(tris),crc(owner),count,axis)
        groups[owner].extend(hulls)
        sections.append(dict(owner=owner,region=key,hulls=len(hulls)))
    return groups,sections


def check(raw):
    for pid,chunks in bc.sur_parts(raw):
        ids=set()
        members=set()
        for tag,blob in chunks:
            if tag==b'hpid':
                ids=set(np.frombuffer(blob,'<u4'))
            if tag==b'surf':
                hulls=bc.surface(blob)['hulls']
                members={h['client'] for h in hulls}
                assert all(h['triangles']>=4 for h in hulls)
        assert ids<=members and pid in members
        if pid==crc('Root'):
            assert crc('HpMount') in ids
            assert members-ids=={crc(k) for k in ('Root',*DAMAGE)}
        else:
            assert members-ids=={pid}


def build(folder=WORK,ship=SHIP,review=REVIEW):
    data=read(folder/'levels.json')
    manifest=read(folder/'manifest.json')
    assert sha(folder/'levels.json')==manifest['levels']
    assert sha(ship)==manifest['animated']['sha256']
    assert sha(DONOR.with_suffix('.sur'))==manifest['source'][str(DONOR.with_suffix('.sur'))]
    groups,sections=regions(data['ship'][0])
    ids,sources=equipment(groups,ship,review)
    hulls=sum(groups.values(),[])
    hulls.append(shield(hulls))
    ids['Root'].add(crc('HpMount'))
    raw=HEADER+bc.chunk(crc('Root'),hulls,set.union(*ids.values()),True)
    caps={}
    for part in DAMAGE:
        local=[bc.sur.make_hull(h.points-ORIGINS[part],h.hull_id) for h in groups[part]]
        raw+=bc.chunk(crc(part),local,ids[part])
        triangles=np.array([np.array(t)[:,:3] for o in data['caps'][part][0] for m,t in o['faces']])
        triangles=triangles-ORIGINS[part]
        count=6 if part in WINGS else 4
        caps[part]=HEADER+bc.chunk(0,bc.section(triangles.round(5),0,count),fixed=True)
    for blob in [raw,*caps.values()]:
        check(blob)
    path=ship.with_suffix('.sur')
    assert not path.exists()
    main=bc.verify(path,raw)
    assert len(main['parts'])==6 and path.read_bytes()==raw
    cuts={}
    for part,blob in caps.items():
        path=ship.parent/cap_path(part).with_suffix('.sur').name
        assert not path.exists()
        cuts[part]=bc.verify(path,blob)
        assert path.read_bytes()==blob
        manifest['caps'][part]['sur_sha256']=sha(path)
    manifest['sur']=main
    save(folder/'manifest.json',manifest,2)
    save(folder/'collision.json',dict(main=main,receivers=cuts,sections=sections,equipment=sources,
        pose='Sc_extend wing 0',shield='HpMount',cmp=sha(ship),donor=sha(DONOR.with_suffix('.sur'))),2)
    print('Flight collision',len(hulls),'hulls',len(sources),'equipment sets',len(cuts),'survivors')


if __name__=='__main__':
    build()
