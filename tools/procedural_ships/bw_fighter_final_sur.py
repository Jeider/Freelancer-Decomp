"""Fighter SUR: current extended geometry, real native equipment hulls, fresh shield."""
import collections
import struct
import numpy as np
from scipy.spatial import ConvexHull
import bw_fighter_final as d
import rh_concept_b_final_damage as damage
from rh_concept_b_v2_sur import read_hulls
from ship_collision_audit import sur_parts,surface
f=d.f
sur=damage.sur


def equipment_source(cmp_path,sur_path):
    _,nodes=d.tree(cmp_path);hp=d.hardpoints(nodes,('Sc_extend wing',0))
    ids={f.mesh.crc(h['name']):k for k,h in hp.items()};result={}
    for pid,chunks in sur_parts(sur_path.read_bytes()):
        if pid!=f.mesh.crc('Root'):continue
        for tag,blob in chunks:
            if tag==b'surf':
                for hid,p in read_hulls(blob):
                    if hid in ids:result.setdefault(ids[hid],[]).append(p)
    return hp,result


def main():
    _,nodes=d.tree(d.ASSETS/'bw_pir_fighter.cmp');tr=d.runtime(nodes);hp=d.hardpoints(nodes,('Sc_extend wing',0))
    own=collections.defaultdict(list);objects=[]
    for ob in d.read('input.json')['objects']:
        p=d.points(ob['groups']);name=d.elite.physical(ob['owner'])
        if len(p)<12 or np.linalg.matrix_rank(p-p[0],tol=1e-5)<3:continue
        triangles=np.concatenate([np.array(g['corners'])[...,:3] for g in ob['groups']])
        lo,hi=p.min(0),p.max(0)
        cuts=np.linspace(lo[2]-.001,hi[2]+.001,5 if len(p)>1000 else 3)
        hs=damage.hull_regions(triangles,f.mesh.crc(name),[[(2,a,b)] for a,b in zip(cuts,cuts[1:])]);assert hs,ob['name']
        covered=np.zeros(len(p),bool)
        for h in hs:
            cv=ConvexHull(h.points);covered|=np.all(p@cv.equations[:,:3].T+cv.equations[:,3]<5e-4,axis=1)
        assert covered.all(),ob['name'];own[name]+=hs
        objects.append(dict(object=ob['name'],owner=name,hulls=len(hs),all_vertices_covered=True,bounds=[lo,hi]))
    native=[equipment_source(d.NATIVE,d.NATIVE.with_suffix('.sur')),
            equipment_source(d.elite.SOURCE/'original.cmp',d.elite.SOURCE/'original.sur')]
    equipment=[];hpids=collections.defaultdict(list)
    for key,h in hp.items():
        if key=='hpmount':continue
        template=None
        for oldhp,embedded in native:
            source=key if key in embedded else None
            if source is None:
                family=next((p for p in ('hpweapon','hpturret','hptorpedo','hpthruster','hpcm','hpmine','hpshield') if key.startswith(p)),None)
                if family:source=next((k for k in embedded if k.startswith(family)),None)
            if source is not None:template=(oldhp[source],embedded[source]);break
        if template is None:continue
        old,volumes=template;owner=d.elite.physical(h['owner'])
        for p in volumes:
            local=(p-old['position'])@np.linalg.inv(np.array(old['orientation'])).T
            p=local@np.array(h['orientation']).T+h['position'];hull=sur.make_hull(p,f.mesh.crc(h['name']))
            own[owner].append(hull);hpids[owner].append(hull.hull_id)
        equipment.append(dict(name=h['name'],visual_owner=h['owner'],collision_owner=owner,native_template=old['name'],real_hulls=len(volumes)))
    assert {'HpWeapon01','HpWeapon02','HpWeapon03','HpWeapon04','HpShield01','HpCM01','HpMine01','HpThruster01'}<={e['name'] for e in equipment}
    aggregate=[h for hs in own.values() for h in hs];p=np.concatenate([h.points for h in aggregate])
    center=(p.min(0)+p.max(0))/2;envelope=sur.make_hull(p,0)
    shield=sur.make_hull(center+(envelope.points-center)*1.06,f.mesh.crc('HpMount'))
    cv=ConvexHull(shield.points);assert np.all(p@cv.equations[:,:3].T+cv.equations[:,3]<2e-4)
    aggregate.append(shield);hpids['Root'].append(shield.hull_id)
    raw=bytearray(b'vers'+struct.pack('<f',2.));parts=[]
    for name,hs in own.items():
        root=name=='Root';r,t=tr[name.lower()];inv=np.linalg.inv(r)
        local=aggregate if root else [sur.make_hull((h.points-t)@inv.T,h.hull_id) for h in hs]
        ids=sorted(set(i for values in hpids.values() for i in values)) if root else sorted(set(hpids[name]))
        blob,lo,hi=sur.encode_surface(local)
        raw+=struct.pack('<II',f.mesh.crc(name),2+int(root)+int(bool(ids)))
        if root:raw+=b'!fxd'
        raw+=b'exts'+struct.pack('<6f',*lo,*hi)+b'surf'+struct.pack('<I',len(blob))+blob
        if ids:raw+=b'hpid'+struct.pack('<I',len(ids))+np.array(ids,'<u4').tobytes()
        parts.append(dict(name=name,hulls=len(local),hardpoint_ids=ids,local_coordinates=True))
    assert {p['name'] for p in parts}=={'Root',*d.PARTS.values()}
    path=d.ASSETS/'bw_pir_fighter.sur';path.write_bytes(raw)
    for pid,chunks in sur_parts(raw):
        assert (b'!fxd' in [tag for tag,_ in chunks])==(pid==f.mesh.crc('Root'))
        for tag,blob in chunks:
            if tag==b'surf':surface(blob)
    d.dump(d.OUT/'sur_check.json',dict(sha256=f.digest(path),cmp_sha256=f.digest(d.ASSETS/'bw_pir_fighter.cmp'),parts=parts,
        objects=objects,equipment=equipment,shield=dict(hardpoint='HpMount',covers_hull_and_equipment=True,bounds=[shield.points.min(0),shield.points.max(0)]),
        pose='static extended flight',physical_bodies=['Root'],lower_tier_removed=True))
    print('SUR READY',len(raw),'bytes;',len(equipment),'real equipment hull sets;',len(parts),'parts',flush=True)


if __name__=='__main__':main()
