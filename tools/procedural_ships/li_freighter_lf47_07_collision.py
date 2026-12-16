"""Static flight collision, physical parts and survivor-only surfaces for LF47/07."""
from collections import defaultdict
import struct
import numpy as np
from scipy.spatial import ConvexHull
import bh_freighter_collision as bc
from li_freighter_lf47_07_export import (MODEL,REVIEW,DONOR,RELEASE,ORIGINS,ENGINES,SLIDES,
    FIXED,GLASS,mesh,sha,read,write,damage_path,triangles)

HEADER=b'vers'+struct.pack('<f',2.)


def physical(owner):
    if owner in SLIDES:
        return FIXED[SLIDES.index(owner)]
    return owner if owner in FIXED+ENGINES else 'Root'


def region(row):
    name=row['label']
    owner=row['owner']
    if owner in SLIDES:
        return 'fan'
    if owner in FIXED:
        return name[2:]
    if owner in ENGINES:
        return 'engine'
    if owner==GLASS or name in ('Rhino frame','Window liner','Cabin fairing','Visor'):
        return 'glass'
    if name in ('Main pressure hull','Transverse belly'):
        return name
    if name=='Forecastle' or name.endswith(('Prow guard','Chine')):
        return 'nose'
    if name.endswith(('Turtleback','Dorsal step','Hold surround')) or name.lower().endswith('roof spine'):
        return 'slope'
    if name.endswith(('Deck lid','Crown rib','Edge rib')) or 'Lid liner' in name:
        return 'slope'
    if 'Hold web' in name or 'Floor track' in name:
        return 'slope'
    return 'bay'


def equipment(groups,model=MODEL,review=REVIEW):
    old=bc.native.hardpoints(bc.native.tree(DONOR)[1])
    hp=bc.native.hardpoints(bc.native.tree(model)[1])
    extended=bc.native.hardpoints(bc.native.tree(review)[1],None)
    assert hp.keys()==extended.keys()==old.keys()
    assert all(np.linalg.norm(h['position']-extended[k]['position'])<.00001 for k,h in hp.items())
    ids={mesh.crc(k):k for k in old}
    shapes=defaultdict(list)
    for pid,chunks in bc.sur_parts(DONOR.with_suffix('.sur').read_bytes()):
        if pid!=mesh.crc('Root'):
            continue
        for tag,blob in chunks:
            if tag==b'surf':
                for crc,p in bc.read_hulls(blob):
                    if crc in ids:
                        shapes[ids[crc]].append(p)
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
            groups[owner].append(bc.sur.make_hull(world,mesh.crc(k)))
            hpid[owner].add(mesh.crc(k))
        sources.append(dict(name=h['name'],owner=owner,from_hp=anchor['name']))
    return hpid,sources


def shield(hulls):
    points=np.concatenate([h.points for h in hulls])
    center=(points.min(0)+points.max(0))/2
    hull=bc.sur.make_hull(center+(points-center)*1.06,mesh.crc('HpMount'))
    equations=ConvexHull(hull.points).equations
    assert np.max(points@equations[:,:3].T+equations[:,3])<.0002
    return hull


def group_hulls(rows):
    buckets=defaultdict(list)
    for row in rows:
        buckets[physical(row['owner']),region(row)].append(triangles(row)[:,:,:3])
    groups=defaultdict(list)
    descriptions=[]
    for (owner,zone),pieces in buckets.items():
        count={'Main pressure hull':5,'Transverse belly':4,'slope':2,'nose':3,
               'fan':3,'engine':2,'Shoulder return':2,'bay':3}.get(zone,1)
        hulls=bc.section(np.concatenate(pieces),mesh.crc(owner),count)
        groups[owner].extend(hulls)
        descriptions.append(dict(owner=owner,zone=zone,hulls=len(hulls)))
    return groups,descriptions


def survivors(caps):
    files={}
    for owner,lods in caps.items():
        hulls=[]
        for i,row in enumerate(lods[0]):
            pts=triangles(row)[:,:,:3]-ORIGINS[owner]
            cuts=1 if i else (4 if owner in ENGINES else 8)
            hulls.extend(bc.section(pts.round(5),0,cuts))
        files[owner]=HEADER+bc.chunk(0,hulls,fixed=True)
    return files


def verify_hulls(raw):
    for pid,chunks in bc.sur_parts(raw):
        ids=set()
        members=set()
        for tag,blob in chunks:
            if tag==b'hpid':
                ids=set(np.frombuffer(blob,'<u4'))
            if tag==b'surf':
                result=bc.surface(blob)
                members=set(h['client'] for h in result['hulls'])
                assert all(h['triangles']>=4 for h in result['hulls'])
        assert ids<=members and pid in members
        if pid==mesh.crc('Root'):
            assert mesh.crc('HpMount') in ids
            assert members-ids=={mesh.crc(k) for k in ('Root',*FIXED,*ENGINES)}
        else:
            assert members-ids=={pid}


def build(release=RELEASE):
    levels=read(release/'levels.json')
    manifest=read(release/'manifest.json')
    model=release/'assets'/MODEL.name
    review=release/REVIEW.name
    def damage(owner):
        return model.parent/damage_path(owner).name
    assert sha(release/'levels.json')==manifest['levels']
    assert sha(model)==manifest['animated']['sha256'] and sha(review)==manifest['review']['sha256']
    source=DONOR.with_suffix('.sur')
    assert manifest['sources'][str(source)]==sha(source)
    assert manifest['sources'][str(DONOR)]==sha(DONOR)
    for owner,report in manifest['caps'].items():
        assert sha(damage(owner))==report['sha256']
    paths=[model]+[damage(k) for k in levels['caps']]
    if any(p.with_suffix('.sur').exists() for p in paths):
        raise FileExistsError('Keep previous SURs')
    groups,descriptions=group_hulls(levels['ship'][0])
    hpid,sources=equipment(groups,model,review)
    hulls=sum(groups.values(),[])
    hulls.append(shield(hulls))
    hpid['Root'].add(mesh.crc('HpMount'))
    raw=HEADER+bc.chunk(mesh.crc('Root'),hulls,set.union(*hpid.values()),True)
    for owner in FIXED+ENGINES:
        local=[bc.sur.make_hull(h.points-ORIGINS[owner],h.hull_id) for h in groups[owner]]
        raw+=bc.chunk(mesh.crc(owner),local,hpid[owner])
    files=survivors(levels['caps'])
    for blob in [raw,*files.values()]:
        verify_hulls(blob)
    path=model.with_suffix('.sur')
    main=bc.verify(path,raw)
    assert len(main['parts'])==5 and path.read_bytes()==raw
    cuts={}
    for owner,blob in files.items():
        path=damage(owner).with_suffix('.sur')
        cuts[owner]=bc.verify(path,blob)
        assert path.read_bytes()==blob
        manifest['caps'][owner]['sur_sha256']=sha(path)
    manifest['sur']=main
    write(release/'manifest.json',manifest,2)
    write(release/'collision.json',dict(main=main,receivers=cuts,sections=descriptions,equipment=sources,
        pose='Sc_extend wing 0',all_vertices_covered=True,shield='HpMount',cmp=sha(model),
        donor=sha(source)),2)
    print('Flight collision',len(hulls),'hulls',len(sources),'equipment sets',len(cuts),'survivors')


if __name__=='__main__':
    build()
