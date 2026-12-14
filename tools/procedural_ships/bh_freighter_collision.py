"""BHF20 full-side collision groups in the extended flight pose."""
from collections import defaultdict
import struct
import numpy as np
from scipy.spatial import ConvexHull
import bw_freighter_final as native
from rh_concept_b_final_damage import sur, hull_regions
from rh_concept_b_v2_sur import read_hulls
from ship_collision_audit import sur_parts, surface
from bh_freighter_release import (
    WORK, ASSETS, NAME, DONOR, ENGINES, SIDES, PARENT, mesh, read, save, sha, triangles,
)


def physical(owner):
    if owner in SIDES+ENGINES:
        return owner
    return PARENT.get(owner,'Root')


def section(ts,crc,count,axis=2):
    edges = np.linspace(ts[:,:,axis].min()-.001,ts[:,:,axis].max()+.001,count+1)
    hulls = hull_regions(ts,crc,[[(axis,a,b)] for a,b in zip(edges,edges[1:])])
    if crc==0:
        # Dp rotations contain sub-microradian terms. Without snapping, a point
        # halfway down a straight edge becomes a near-zero-area IVP triangle.
        hulls = [sur.make_hull(h.points.round(5),crc) for h in hulls]
    pts = ts.reshape(-1,3)
    covered = np.zeros(len(pts),bool)
    for h in hulls:
        eq = ConvexHull(h.points).equations
        covered |= np.all(pts@eq[:,:3].T+eq[:,3]<.0005,axis=1)
    assert covered.all(),(crc,count,sum(~covered))
    return hulls


def chunk(pid,hulls,ids=(),fixed=False):
    data,lo,hi = sur.encode_surface(hulls)
    raw = bytearray(struct.pack('<II',pid,2+int(fixed)+int(bool(ids))))
    if fixed:
        raw += b'!fxd'
    raw += b'exts'+struct.pack('<6f',*lo,*hi)+b'surf'+struct.pack('<I',len(data))+data
    if ids:
        raw += b'hpid'+struct.pack('<I',len(ids))+np.array(sorted(ids),'<u4').tobytes()
    return raw


def verify(path,raw):
    path.write_bytes(raw)
    report = []
    for pid,chunks in sur_parts(path.read_bytes()):
        info = dict(crc=pid)
        for tag,blob in chunks:
            if tag==b'surf':
                surface(blob)
                info['hulls'] = len(read_hulls(blob))
            if tag==b'hpid':
                info['equipment'] = np.frombuffer(blob,'<u4').tolist()
        report.append(info)
    return dict(sha256=sha(path),parts=report)


def build():
    source = DONOR.with_suffix('.sur')
    old = native.hardpoints(native.tree(DONOR)[1])
    ids = {mesh.crc(k):k for k in old}
    shapes = defaultdict(list)
    for pid,chunks in sur_parts(source.read_bytes()):
        if pid!=mesh.crc('Root'):
            continue
        for tag,blob in chunks:
            if tag==b'surf':
                for crc,p in read_hulls(blob):
                    if crc in ids:
                        shapes[ids[crc]].append(p)
    assert 'hpmount' in shapes
    cmp = ASSETS/(NAME+'.cmp')
    hp = native.hardpoints(native.tree(cmp)[1])
    data = read(WORK/'geometry.json')
    origins = {k:np.array(v['origin']) for k,v in data['parts'].items()}
    buckets = defaultdict(list)
    for o in data['objects']:
        owner,label = o['owner'],o['label']
        # Do not let the undamaged center's collision bridge either wing.
        if owner in SIDES:
            zone = 'socket' if label.endswith('foredeck') else 'skate'
        elif owner in PARENT:
            zone = 'slider'
        elif owner in ENGINES:
            zone = 'bell' if label=='Exhaust bell' else 'pod'
        elif label.endswith(('drive pylon','ventral fin','intake ramp')):
            zone = label
        elif label in ('Centre intake','Ventral keel','HpWeapon01 seat','port brow','starboard brow'):
            zone = 'nose'
        elif label in ('LI window frame','LI glazing','Canopy saddle'):
            zone = 'canopy'
        elif label=='Continuous dorsal fairing':
            zone = 'hump'
        else:
            zone = 'hold'
        buckets[physical(owner),zone].append(triangles(o)[:,:,:3]+origins[owner])
    own = defaultdict(list)
    details = []
    for (name,zone),items in buckets.items():
        cuts = {'skate':4,'pod':3,'bell':2,'nose':3,'hold':3,'hump':2}.get(zone,1)
        hulls = section(np.concatenate(items),mesh.crc(name),cuts)
        own[name].extend(hulls)
        details.append(dict(owner=name,zone=zone,hulls=len(hulls)))
    equipment = []
    hpid = defaultdict(set)
    for k,h in hp.items():
        if k=='hpmount':
            continue
        donor = k
        if k not in shapes:
            family = k.rstrip('0123456789')
            donor = next((key for key in shapes if key.rstrip('0123456789')==family),None)
        if not donor:
            continue
        anchor = old[donor]
        owner = physical(h['owner'])
        for pts in shapes[donor]:
            local = (pts-anchor['position'])@np.linalg.inv(anchor['orientation']).T
            world = local@h['orientation'].T+h['position']
            own[owner].append(sur.make_hull(world,mesh.crc(k)))
            hpid[owner].add(mesh.crc(k))
        equipment.append(dict(name=h['name'],owner=owner,from_hp=old[donor]['name']))
    all_hulls = sum(own.values(),[])
    pts = np.concatenate([h.points for h in all_hulls])
    center = (pts.min(0)+pts.max(0))/2
    shield = sur.make_hull(center+(pts-center)*1.06,mesh.crc('HpMount'))
    eq = ConvexHull(shield.points).equations
    assert np.max(pts@eq[:,:3].T+eq[:,3])<.0002
    all_hulls.append(shield)
    hpid['Root'].add(shield.hull_id)
    header = b'vers'+struct.pack('<f',2.)
    raw = header+chunk(mesh.crc('Root'),all_hulls,set.union(*hpid.values()),True)
    for owner in SIDES+ENGINES:
        local = [sur.make_hull(h.points-origins[owner],h.hull_id) for h in own[owner]]
        raw += chunk(mesh.crc(owner),local,hpid[owner])
    main = verify(cmp.with_suffix('.sur'),raw)
    assert len(main['parts'])==5
    cuts = {}
    manifest = read(WORK/'manifest.json')
    for owner,cap in read(WORK/'caps.json').items():
        hulls = []
        for i,obj in enumerate(cap['levels'][0]):
            axis = 0 if owner in SIDES else 2
            count = 1 if i else (6 if owner in ENGINES else 12)
            hulls.extend(section(triangles(obj)[:,:,:3].round(5),0,count,axis))
        file = ASSETS / (NAME+'_dmg_'+owner.removesuffix('_lod1')+'.sur')
        cuts[owner] = verify(file,header+chunk(0,hulls,fixed=True))
        manifest['caps'][owner]['sur_sha256'] = sha(file)
    manifest['sur'] = main
    save('manifest.json',manifest,True)
    save('collision.json',dict(main=main,receivers=cuts,sections=details,equipment=equipment,
         pose='Sc_extend wing 0',all_vertices_covered=True,shield='HpMount',cmp=sha(cmp),donor=sha(source)),True)
    print('Flight collision',len(all_hulls),'hulls,',len(equipment),'equipment sets, 4 survivor surfaces')


if __name__=='__main__':
    build()
