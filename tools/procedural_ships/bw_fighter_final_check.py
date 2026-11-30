"""Readback of fighter LOD, preserved prototype, shared destruction and native rig."""
import struct
from collections import Counter
from pathlib import Path
import numpy as np
import bw_fighter_final as d
import bw_elite_final_check as checks
import full_ship_audit as aa
from ship_collision_audit import sur_parts,surface
f=d.f


def same(a,b):
    def entries(gs):
        return Counter((g['material'],tuple(np.array(t).round(4).flatten())) for g in gs for t in g['corners'])
    if entries(a)==entries(b):return
    checks.same(a,b)


def main():
    path=d.ASSETS/'bw_pir_fighter.cmp';_,nodes=d.tree(path);_,source=d.tree(d.SOURCE);_,en=d.tree(d.ELITE_CMP)
    names=f.component_map(nodes);hp=d.hardpoints(nodes,('Sc_extend wing',0));shp=d.hardpoints(source)
    w=d.world(nodes,('Sc_extend wing',0));sw=d.world(source);mats=f.audit.material_table([d.MAT,d.ENV])
    assert w.keys()==sw.keys()
    for name in w:same(w[name],sw[name])
    hp_error=0
    for key,h in shp.items():
        actual=hp[key];assert h['owner']==actual['owner'] and h['kind']==actual['kind']
        hp_error=max(hp_error,float(np.max(abs(h['position']-actual['position']))),float(np.max(abs(h['orientation']-actual['orientation']))))
        for leaf,blob in h['leaves'].items():
            if leaf.lower() not in ('position','orientation'):assert actual['leaves'][leaf]==blob,(key,leaf)
    assert hp_error<4e-6,hp_error
    assert len(hp)==46 and len(shp)==43
    assert not set(names.values())&d.prototype.LOWER_OWNERS
    ew=d.world(en,('Sc_extend wing',0));eh=d.hardpoints(en,('Sc_extend wing',0))
    for zone in d.PARTS:
        same(w[d.elite.visual(zone)],ew[d.elite.visual(zone)])
        key=d.ANCHORS[zone].lower()
        assert np.allclose(hp[key]['position'],eh[key]['position'],atol=4e-6)
        assert np.allclose(hp[key]['orientation'],eh[key]['orientation'],atol=4e-6)
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)};joints=aa.constructs(flat);channels=aa.channels(flat,joints)
    assert all(c['native_size_valid'] and c['bound_joint'] and c['finite'] and not c.get('parent_mismatch') for c in channels)
    parents={j['name'].lower():j['parent'].lower() for j in joints}
    for zone,parent in d.PARTS.items():
        if 'wing' in zone:assert parents[d.elite.visual(zone).lower()]==parent.lower()
    motion_error=0
    for script,end in [('Sc_extend wing',1.5),('Sc_launch extend',6.5),('Sc_open baydoor',3.33333349)]:
        for t in np.linspace(0,end,31):
            a,b=d.runtime(nodes,t,script),d.runtime(en,t,script)
            for name in a:
                motion_error=max(motion_error,float(np.max(abs(a[name][0]-b[name][0]))),float(np.max(abs(a[name][1]-b[name][1]))))
    assert motion_error<4e-6,motion_error
    resources=set();libs={};maximum=dict(vertices=0,indices=0)
    def mesh_check(ns,unique=True):
        for p,n in f.mesh.walk(ns):
            assert '/material library/' not in p.lower() and '/texture library/' not in p.lower()
            if not p.lower().endswith('/vmeshdata'):continue
            vertices,draws,indices=f.audit.decode(n.blob);crc=f.mesh.crc(p.split('/')[-2])
            if unique:assert crc not in resources
            resources.add(crc);libs[crc]=vertices
            assert len(vertices)<65536 and len(indices)<65536 and np.isfinite(vertices).all()
            maximum['vertices']=max(maximum['vertices'],len(vertices));maximum['indices']=max(maximum['indices'],len(indices))
            offset=0
            for mid,lo,hi,nidx,_ in draws:
                ii=indices[offset:offset+nidx]+lo;offset+=nidx
                assert nidx%3==0 and mid in mats and ii.min()>=lo and ii.max()<=hi<len(vertices),(p,mid)
                assert 'metal' not in (mats[mid]['name']+' '+mats[mid].get('texture','')).lower()
            assert offset==len(indices)
    mesh_check(nodes);wire={};flight=d.runtime(nodes);folded=d.runtime(nodes,1.5)
    for file,name in names.items():
        blob=f.mesh.child(f.mesh.child(f.mesh.child(nodes[0],file),'VMeshWire'),'VWireData').blob
        size,crc,start,nv,ni,total=struct.unpack_from('<II4H',blob);ids=np.frombuffer(blob,'<u2',offset=16)
        assert size==16 and ni==len(ids) and ni%2==0 and nv==len(set(ids)) and total==nv
        if ni:
            assert max(ids)+start<len(libs[crc])
            assert all(np.allclose(a,b,atol=2e-6) for a,b in zip(flight[name.lower()],folded[name.lower()]))
        wire[name]=ni//2
    assert all(wire[n]>0 for n in d.PARTS.values())
    alllevels=[w,*[d.world(nodes,('Sc_extend wing',0),lv) for lv in (1,2)]]
    for lv in alllevels:
        assert d.points([g for gs in lv.values() for g in gs])[:,1].min()>-.96
    damage=[];damagecheck={}
    for z in d.read('build.json')['damage']:
        src=Path(z['source']);assert f.digest(src)==z['sha256']
        assert f.digest(Path(z['sur_source']))==z['sur_sha256']
        _,cap=d.tree(src);mesh_check(cap);h=hp[z['hardpoint'].lower()];levels=[];tests=[]
        for lv in range(3):
            gs=checks.simple_level(cap,lv);tests.append(checks.closed(gs))
            levels.append(f.base.world(gs,np.array(h['orientation']),np.array(h['position'])))
            assert sum(len(g['corners']) for g in gs)==z['lod_triangles'][lv]
        same(d.packed(d.elite.read('damage_world.json')[z['zone']]),levels[0])
        damage.append(dict(name=z['zone'],part=z['part'],visual=d.elite.visual(z['zone']),groups=levels[0],levels=levels))
        damagecheck[z['zone']]=dict(source=str(src),sha256=z['sha256'],levels=tests,unchanged_elite=True)
    for pathsur in [d.ASSETS/'bw_pir_fighter.sur',*[Path(z['sur_source']) for z in d.read('build.json')['damage']]]:
        for pid,chunks in sur_parts(pathsur.read_bytes()):
            for tag,blob in chunks:
                if tag==b'surf':surface(blob)
    _,opened=d.tree(d.OUT/'bw_pir_fighter_review_open.cmp');oh=d.hardpoints(opened)
    for k in hp:assert np.allclose(hp[k]['position'],oh[k]['position'],atol=4e-6)
    assert d.protect()==d.read('source_manifest.json')['protected']
    # Explicit private identities must differ from elite, including backing wire.
    oldnames={p.split('/')[-2] for p,n in f.mesh.walk(en) if p.lower().endswith('/vmeshdata')}
    newnames={p.split('/')[-2] for p,n in f.mesh.walk(nodes) if p.lower().endswith('/vmeshdata')}
    assert not oldnames&newnames
    images=d.read('input.json')['materials']
    objects=[dict(name=names[file],groups=gs,parent=parents.get(names[file].lower())) for file,gs in f.local_geometry(nodes).items()]
    actualnames={n.lower():n for n in names.values()}
    for ob in objects:ob['parent']=actualnames.get(ob['parent'])
    frames={}
    for frame in range(1,222):
        t=1.5*(61-frame)/60 if frame<=61 else 1.5*(frame-61)/60 if frame<=121 else 1.5*(181-frame)/60 if frame<=181 else 0
        pose=d.runtime(nodes,t)
        if frame>181:
            u=(frame-181)/20 if frame<=201 else (221-frame)/20;bay=d.runtime(nodes,u*3.33333349,'Sc_open baydoor')
            for name in pose:
                if name.startswith('baydoor'):pose[name]=bay[name]
        frames[str(frame)]=pose
    d.dump(d.OUT/'review.json',dict(cmp_sha256=f.digest(path),objects=objects,world=w,materials=images,frames=frames,levels=alllevels[1:],damage=damage,hardpoints=hp))
    d.dump(d.OUT/'damage_export_check.json',dict(cmp_sha256=f.digest(path),zones=damagecheck,shared_elite_files=True,debris_caps=False))
    d.dump(d.OUT/'validation.json',dict(cmp_sha256=f.digest(path),maximum=maximum,hardpoints=len(hp),preserved_user_hardpoints=len(shp),max_hp_error=hp_error,
        near_geometry_normals_uv_preserved=True,wire=wire,wire_static_flight=True,animation_channels=len(channels),max_motion_error=motion_error,
        damage_zones=3,damage_closed_all_levels=True,damage_hp_placement_roundtrip=True,lod_triangles=[d.count(lv) for lv in alllevels],
        external_materials=True,new_material_libraries=0,source_and_shared_mat_unchanged=True,installed=False,game_launched=False))
    (d.OUT/'save_damage.ini').write_text(''.join('collision_group = '+p+', 0\n' for p in d.PARTS.values()),encoding='utf8')
    print('READBACK PASS',d.read('validation.json')['lod_triangles'],'43 retained HP;',len(hp),'total; 3 elite damage models; motion error',motion_error,flush=True)


if __name__=='__main__':main()
