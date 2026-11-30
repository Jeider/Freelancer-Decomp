"""Static flight collision with native equipment shapes and a rebuilt shield."""
import collections,struct
import numpy as np
from scipy.spatial import ConvexHull
import bw_elite_final as d
import rh_concept_b_final_damage as damage
from rh_concept_b_v2_sur import read_hulls
from ship_collision_audit import sur_parts,surface
f=d.f;sur=damage.sur


def main(model_name='bw_pir_elite'):
    _,ns=d.tree(d.ASSETS/(model_name+'.cmp'));tr=d.runtime(ns);hp=d.hardpoints(ns,('Sc_extend wing',0))
    own=collections.defaultdict(list);report=[]
    for ob in d.read('input.json')['objects']:
        p=d.points(ob['groups']);name=d.physical(ob['owner'])
        if len(p)<12 or np.linalg.matrix_rank(p-p[0],tol=1e-5)<3:continue
        triangles=np.concatenate([np.array(g['corners'])[...,:3] for g in ob['groups']]);lo=p.min(0);hi=p.max(0)
        # Independent authored volumes keep hull/keel/gondola and wing sockets separate.
        axis=1 if 'sidebar' in ob['owner'] else 2
        cuts=np.linspace(lo[axis]-.001,hi[axis]+.001,14 if axis==1 else 5 if len(p)>1000 else 3)
        hs=damage.hull_regions(triangles,f.mesh.crc(name),[[(axis,a,b)] for a,b in zip(cuts,cuts[1:])]);assert hs,ob['name']
        covered=np.zeros(len(p),bool)
        for h in hs:
            cv=ConvexHull(h.points);covered|=np.all(p@cv.equations[:,:3].T+cv.equations[:,3]<5e-4,axis=1)
        assert covered.all(),(ob['name'],sum(~covered));own[name]+=hs
        report.append(dict(object=ob['name'],owner=name,hulls=len(hs),partition_axis=axis,all_vertices_covered=True))
    _,native=d.tree(d.SOURCE/'original.cmp');oldhp=d.hardpoints(native,('Sc_extend wing',0));ids={f.mesh.crc(h['name']):k for k,h in oldhp.items()};embedded={}
    for pid,chunks in sur_parts((d.SOURCE/'original.sur').read_bytes()):
        if pid!=f.mesh.crc('Root'):continue
        for tag,blob in chunks:
            if tag==b'surf':
                for cid,p in read_hulls(blob):
                    if cid in ids:embedded.setdefault(ids[cid],[]).append(p)
    assert 'hpmount' in embedded
    equipment=[];hpids=collections.defaultdict(list)
    for key,h in hp.items():
        if key in ('hpmount','hpoldthruster01'):continue
        source=key if key in embedded else None
        if source is None:
            family=next((p for p in ('hpweapon','hpturret','hptorpedo','hpthruster','hpcm','hpmine','hpshield') if key.startswith(p)),None)
            if family:source=next((k for k in embedded if k.startswith(family)),None)
        if source is None:continue
        old=oldhp[source];owner=d.physical(h['owner'])
        for p in embedded[source]:
            local=(p-old['position'])@np.linalg.inv(np.array(old['orientation'])).T
            world=local@np.array(h['orientation']).T+h['position'];hull=sur.make_hull(world,f.mesh.crc(h['name']))
            own[owner].append(hull);hpids[owner].append(hull.hull_id)
        equipment.append(dict(name=h['name'],visual_owner=h['owner'],collision_owner=owner,native_template=old['name'],real_hulls=len(embedded[source])))
    aggregate=[h for hs in own.values() for h in hs];p=np.concatenate([h.points for h in aggregate]);center=(p.min(0)+p.max(0))/2
    envelope=sur.make_hull(p,0);shield=sur.make_hull(center+(envelope.points-center)*1.06,f.mesh.crc('HpMount'));cv=ConvexHull(shield.points)
    assert np.all(p@cv.equations[:,:3].T+cv.equations[:,3]<2e-4)
    aggregate.append(shield);hpids['Root'].append(shield.hull_id);raw=bytearray(b'vers'+struct.pack('<f',2.));parts=[]
    for name,hs in own.items():
        root=name=='Root';r,t=tr.get(name.lower(),(np.eye(3),np.zeros(3)));inv=np.linalg.inv(r)
        # Separate SUR chunks live in their semantic static parent's coordinates.
        local=aggregate if root else [sur.make_hull((h.points-t)@inv.T,h.hull_id) for h in hs]
        ids=sorted(set(i for vs in hpids.values() for i in vs)) if root else sorted(set(hpids[name]));blob,lo,hi=sur.encode_surface(local)
        raw+=struct.pack('<II',f.mesh.crc(name),2+int(root)+int(bool(ids)))
        if root:raw+=b'!fxd'
        raw+=b'exts'+struct.pack('<6f',*lo,*hi)+b'surf'+struct.pack('<I',len(blob))+blob
        if ids:raw+=b'hpid'+struct.pack('<I',len(ids))+np.array(ids,'<u4').tobytes()
        parts.append(dict(name=name,hulls=len(local),hardpoint_ids=ids,local_coordinates=True))
    path=d.ASSETS/(model_name+'.sur');path.write_bytes(raw)
    for pid,chunks in sur_parts(raw):
        assert (b'!fxd' in [tag for tag,_ in chunks])==(pid==f.mesh.crc('Root'))
        for tag,blob in chunks:
            if tag==b'surf':surface(blob)
    d.dump(d.OUT/'sur_check.json',dict(sha256=f.digest(path),parts=parts,objects=report,equipment=equipment,shield=dict(hardpoint='HpMount',covers_hull_and_equipment=True,bounds=[shield.points.min(0),shield.points.max(0)]),pose='static extended flight',physical_bodies=['Root'],source_sha256=f.digest(d.SOURCE/'original.sur')))
    print('SUR READY',len(raw),'bytes;',len(equipment),'actual native equipment hull sets',flush=True)


if __name__=='__main__':main()
